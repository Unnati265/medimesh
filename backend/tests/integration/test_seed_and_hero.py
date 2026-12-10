from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.engine.domain import ConsumptionMultiplierItem, Scenario
from app.engine.pipeline import run_pipeline
from app.engine.simulation import run_simulation
from app.models.master import Facility, Medicine
from app.seed.generate import seed_database
from app.services.snapshot_service import build_snapshot


def test_seeded_hero_and_edge_cases_in_range():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    db = Session()

    try:
        summary = seed_database(db, drop_existing=True)
        assert summary["facilities"] == 6
        assert summary["medicines"] == 15

        snap = build_snapshot(db)
        res = run_pipeline(snap)

        fac_by_code = {f.code: f for f in db.query(Facility).all()}
        med_by_code = {m.code: m for m in db.query(Medicine).all()}

        fa = fac_by_code["F-A"].id
        fb = fac_by_code["F-B"].id
        fc = fac_by_code["F-C"].id
        fd = fac_by_code["F-D"].id
        fe = fac_by_code["F-E"].id
        ff = fac_by_code["F-F"].id

        amox = med_by_code["MED-01"].id
        ins = med_by_code["MED-02"].id
        met = med_by_code["MED-03"].id
        para = med_by_code["MED-04"].id
        ator = med_by_code["MED-07"].id
        ceft = med_by_code["MED-08"].id
        metro = med_by_code["MED-09"].id
        ondan = med_by_code["MED-13"].id

        # 1. F-A Amoxicillin predicted shortage
        rk_a_amox = res.baseline_risks[(fa, amox)]
        assert rk_a_amox.risk_class in ("CRITICAL", "HIGH")
        assert rk_a_amox.p50_stockout_days is not None and 2.5 <= rk_a_amox.p50_stockout_days <= 5.5
        assert rk_a_amox.p90_stockout_days is not None and rk_a_amox.p90_stockout_days < rk_a_amox.p50_stockout_days
        assert rk_a_amox.lead_time_eff_days == 7.0
        assert rk_a_amox.stockout_prob_in_lead > 0.8
        driver_codes = {d.code for d in rk_a_amox.drivers}
        assert {"LOW_COVER", "DEMAND_RISING", "NO_OPEN_PO"}.issubset(driver_codes)

        # 2. F-B Amoxicillin surplus >= 50 and B1 wastage risk
        sr_b_amox = res.surpluses[(fb, amox)]
        assert sr_b_amox.transferable_surplus_qty >= 50
        b1_exp = [e for e in res.baseline_expiry[(fb, amox)] if e.batch_no == "AMOX-B1"][0]
        assert b1_exp.wastage_qty_p50 > 0
        assert b1_exp.expiry_class == "RED"

        # 3. Feasible B -> A Amoxicillin proposal from B1, qty 15..25
        amox_props = [p for p in res.redistribution.proposals if p.medicine_id == amox and p.donor_facility_id == fb and p.receiver_facility_id == fa]
        assert len(amox_props) == 1
        p_amox = amox_props[0]
        assert 15 <= p_amox.qty <= 25 and p_amox.qty % 5 == 0
        assert p_amox.eta_days < 1.0
        assert any(b.batch_no == "AMOX-B1" for b in p_amox.batches)
        assert all(c.passed for c in p_amox.constraints)

        # 4. Verified reduced risk after proposal
        after_a_amox = res.after_risks[(fa, amox)]
        assert after_a_amox.p50_stockout_days is None or after_a_amox.p50_stockout_days > 7.0
        assert after_a_amox.risk_class in ("LOW", "MEDIUM")
        assert res.after_risks[(fb, amox)].risk_class == "LOW"
        b1_after = [e for e in res.after_expiry[(fb, amox)] if e.batch_no == "AMOX-B1"][0]
        assert b1_after.wastage_qty_p50 < b1_exp.wastage_qty_p50

        # 5. Adjusted procurement at A for Amoxicillin
        rec_a_amox = [r for r in res.procurement if r.facility_id == fa and r.medicine_id == amox]
        assert len(rec_a_amox) == 1
        assert rec_a_amox[0].recommended_qty < rec_a_amox[0].baseline_qty
        assert res.kpis.procurement_cost_avoided > 0

        # 6. Cold-chain Insulin A -> B
        ins_props = [p for p in res.redistribution.proposals if p.medicine_id == ins and p.donor_facility_id == fa and p.receiver_facility_id == fb]
        assert len(ins_props) == 1
        assert "Cold-Chain" in ins_props[0].vehicle_name

        # 7. Expiry-driven Metformin C -> B
        met_props = [p for p in res.redistribution.proposals if p.medicine_id == met and p.donor_facility_id == fc and p.receiver_facility_id == fb]
        assert len(met_props) == 1
        assert met_props[0].wastage_avoided_units > 0

        # 8. Honesty case: Periyapatna Ceftriaxone unmatched due to ETA
        ceft_unmatched = [u for u in res.redistribution.unmatched_shortages if u.facility_id == ff and u.medicine_id == ceft]
        assert len(ceft_unmatched) == 1
        assert any(r.first_failing_constraint == "ETA_SAFETY" for r in ceft_unmatched[0].candidate_rejections)

        # Extra engineered cases:
        # Expired batch at F-D Metronidazole
        metro_exp = [e for e in res.baseline_expiry[(fd, metro)] if e.batch_no == "METRO-EXP"][0]
        assert metro_exp.expiry_class == "EXPIRED"
        assert metro_exp.recommended_action == "QUARANTINE_WRITEOFF"

        # Slow mover at F-E Atorvastatin
        ator_exp = res.baseline_expiry[(fe, ator)][0]
        assert ator_exp.wastage_qty_p50 > 0
        assert ator_exp.recommended_action in ("RETURN_OR_EXCHANGE", "LOCAL_PRIORITY_STOP_ORDER")

        # Shelf-life rejection on Paracetamol (F-D receiver, F-E donor rejected by SHELF_LIFE)
        para_unmatched = [u for u in res.redistribution.unmatched_shortages if u.facility_id == fd and u.medicine_id == para]
        assert len(para_unmatched) == 1
        assert any(r.first_failing_constraint == "SHELF_LIFE" for r in para_unmatched[0].candidate_rejections)

        # Sparse <28d series at F-F Ondansetron
        fc_ondan = res.forecasts[(ff, ondan)]
        assert fc_ondan.sufficient_data is False
        assert fc_ondan.confidence == "low"

        # What-if check
        sim = run_simulation(
            snap,
            Scenario(consumption_multipliers=[ConsumptionMultiplierItem(multiplier=1.4, facility_id=fa, medicine_id=amox)]),
            res,
        )
        assert len(sim.changed_items) >= 1
    finally:
        db.close()
