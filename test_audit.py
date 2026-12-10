import sys
sys.path.insert(0, 'backend')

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

engine = create_engine(
    'sqlite:///:memory:',
    connect_args={'check_same_thread': False},
    poolclass=StaticPool,
    future=True,
)

@event.listens_for(engine, 'connect')
def _fk_on(dbapi_conn, _rec):
    cur = dbapi_conn.cursor()
    cur.execute('PRAGMA foreign_keys=ON')
    cur.close()

Base.metadata.create_all(bind=engine)
Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
db = Session()

try:
    summary = seed_database(db, drop_existing=True)
    assert summary['facilities'] == 6
    assert summary['medicines'] == 15

    snap = build_snapshot(db)
    res = run_pipeline(snap)

    fac_by_code = {f.code: f for f in db.query(Facility).all()}
    med_by_code = {m.code: m for m in db.query(Medicine).all()}

    fa = fac_by_code['F-A'].id
    fb = fac_by_code['F-B'].id
    fc = fac_by_code['F-C'].id
    fd = fac_by_code['F-D'].id
    fe = fac_by_code['F-E'].id
    ff = fac_by_code['F-F'].id

    amox = med_by_code['MED-01'].id
    ins = med_by_code['MED-02'].id
    met = med_by_code['MED-03'].id
    para = med_by_code['MED-04'].id
    ator = med_by_code['MED-07'].id
    ceft = med_by_code['MED-08'].id
    metro = med_by_code['MED-09'].id
    ondan = med_by_code['MED-13'].id

    # 1. F-A Amoxicillin predicted shortage
    rk_a_amox = res.baseline_risks[(fa, amox)]
    assert rk_a_amox.risk_class in ('CRITICAL', 'HIGH'), f'Expected CRITICAL or HIGH, got {rk_a_amox.risk_class}'
    assert rk_a_amox.p50_stockout_days is not None and 2.5 <= rk_a_amox.p50_stockout_days <= 5.5, f'p50_stockout_days: {rk_a_amox.p50_stockout_days}'
    assert rk_a_amox.p90_stockout_days is not None and rk_a_amox.p90_stockout_days < rk_a_amox.p50_stockout_days, f'p90 < p50: {rk_a_amox.p90_stockout_days} < {rk_a_amox.p50_stockout_days}'
    assert rk_a_amox.lead_time_eff_days == 7.0
    assert rk_a_amox.stockout_prob_in_lead > 0.8
    driver_codes = {d.code for d in rk_a_amox.drivers}
    assert {'LOW_COVER', 'DEMAND_RISING', 'NO_OPEN_PO'}.issubset(driver_codes), f'Missing drivers: {driver_codes}'
    print('PASS: #1 F-A Amoxicillin predicted shortage')

    # 2. F-B Amoxicillin surplus >= 50 and B1 wastage risk
    sr_b_amox = res.surpluses[(fb, amox)]
    assert sr_b_amox.transferable_surplus_qty >= 50, f'Expected >= 50, got {sr_b_amox.transferable_surplus_qty}'
    b1_exp = [e for e in res.baseline_expiry[(fb, amox)] if e.batch_no == 'AMOX-B1'][0]
    assert b1_exp.wastage_qty_p50 > 0, f'Expected wastage > 0, got {b1_exp.wastage_qty_p50}'
    assert b1_exp.expiry_class == 'RED', f'Expected RED, got {b1_exp.expiry_class}'
    print('PASS: #2 F-B Amoxicillin surplus and B1 wastage')

    # 3. Feasible B -> A Amoxicillin proposal from B1, qty 15..25
    amox_props = [p for p in res.redistribution.proposals if p.medicine_id == amox and p.donor_facility_id == fb and p.receiver_facility_id == fa]
    assert len(amox_props) == 1, f'Expected 1 proposal, got {len(amox_props)}'
    p_amox = amox_props[0]
    assert 15 <= p_amox.qty <= 25 and p_amox.qty % 5 == 0, f'Expected qty 15-25 multiple of 5, got {p_amox.qty}'
    assert p_amox.eta_days < 1.0, f'Expected eta_days < 1.0, got {p_amox.eta_days}'
    assert any(b.batch_no == 'AMOX-B1' for b in p_amox.batches), 'Expected AMOX-B1 in batches'
    assert all(c.passed for c in p_amox.constraints), 'Expected all constraints passed'
    print('PASS: #3 B -> A Amoxicillin proposal qty 15-25 from B1')

    # 4. Verified reduced risk after proposal
    after_a_amox = res.after_risks[(fa, amox)]
    assert after_a_amox.p50_stockout_days is None or after_a_amox.p50_stockout_days > 7.0, f'Expected > 7.0 or None, got {after_a_amox.p50_stockout_days}'
    assert after_a_amox.risk_class in ('LOW', 'MEDIUM'), f'Expected LOW or MEDIUM, got {after_a_amox.risk_class}'
    assert res.after_risks[(fb, amox)].risk_class == 'LOW', f'Expected LOW at F-B, got {res.after_risks[(fb, amox)].risk_class}'
    b1_after = [e for e in res.after_expiry[(fb, amox)] if e.batch_no == 'AMOX-B1'][0]
    assert b1_after.wastage_qty_p50 < b1_exp.wastage_qty_p50, f'Expected reduced wastage: before={b1_exp.wastage_qty_p50}, after={b1_after.wastage_qty_p50}'
    print('PASS: #4 Reduced risk after proposal')

    # 5. Adjusted procurement at A for Amoxicillin
    rec_a_amox = [r for r in res.procurement if r.facility_id == fa and r.medicine_id == amox]
    assert len(rec_a_amox) == 1, f'Expected 1 procurement rec, got {len(rec_a_amox)}'
    assert rec_a_amox[0].recommended_qty < rec_a_amox[0].baseline_qty, f'rec < baseline: {rec_a_amox[0].recommended_qty} vs {rec_a_amox[0].baseline_qty}'
    assert res.kpis.procurement_cost_avoided > 0, f'Expected cost avoided > 0, got {res.kpis.procurement_cost_avoided}'
    print('PASS: #5 Adjusted procurement at A')

    # 6. Cold-chain Insulin A -> B
    ins_props = [p for p in res.redistribution.proposals if p.medicine_id == ins and p.donor_facility_id == fa and p.receiver_facility_id == fb]
    assert len(ins_props) == 1, f'Expected 1 insulin proposal, got {len(ins_props)}'
    assert 'Cold-Chain' in ins_props[0].vehicle_name, f'Expected Cold-Chain vehicle, got {ins_props[0].vehicle_name}'
    print('PASS: #6 Cold-chain Insulin A -> B')

    # 7. Expiry-driven Metformin C -> B
    met_props = [p for p in res.redistribution.proposals if p.medicine_id == met and p.donor_facility_id == fc and p.receiver_facility_id == fb]
    assert len(met_props) == 1, f'Expected 1 metformin proposal, got {len(met_props)}'
    assert met_props[0].wastage_avoided_units > 0, f'Expected wastage_avoided_units > 0, got {met_props[0].wastage_avoided_units}'
    print('PASS: #7 Expiry-driven Metformin C -> B')

    # 8. Honesty case: Periyapatna Ceftriaxone unmatched due to ETA
    ceft_unmatched = [u for u in res.redistribution.unmatched_shortages if u.facility_id == ff and u.medicine_id == ceft]
    assert len(ceft_unmatched) == 1, f'Expected 1 unmatched ceft, got {len(ceft_unmatched)}'
    assert any(r.first_failing_constraint == 'ETA_SAFETY' for r in ceft_unmatched[0].candidate_rejections), f'Expected ETA_SAFETY, got {[r.first_failing_constraint for r in ceft_unmatched[0].candidate_rejections]}'
    print('PASS: #8 Periyapatna Ceftriaxone unmatched ETA')

    # Expired batch at F-D Metronidazole
    metro_exp = [e for e in res.baseline_expiry[(fd, metro)] if e.batch_no == 'METRO-EXP'][0]
    assert metro_exp.expiry_class == 'EXPIRED', f'Expected EXPIRED, got {metro_exp.expiry_class}'
    assert metro_exp.recommended_action == 'QUARANTINE_WRITEOFF', f'Expected QUARANTINE_WRITEOFF, got {metro_exp.recommended_action}'
    print('PASS: #9 Expired Metronidazole at F-D')

    # Slow mover at F-E Atorvastatin
    ator_exp = res.baseline_expiry[(fe, ator)][0]
    assert ator_exp.wastage_qty_p50 > 0, f'Expected wastage > 0, got {ator_exp.wastage_qty_p50}'
    assert ator_exp.recommended_action in ('RETURN_OR_EXCHANGE', 'LOCAL_PRIORITY_STOP_ORDER'), f'Expected RETURN_OR_EXCHANGE or LOCAL_PRIORITY_STOP_ORDER, got {ator_exp.recommended_action}'
    print('PASS: #10 Slow mover Atorvastatin at F-E')

    # Shelf-life rejection on Paracetamol
    para_unmatched = [u for u in res.redistribution.unmatched_shortages if u.facility_id == fd and u.medicine_id == para]
    assert len(para_unmatched) == 1, f'Expected 1 unmatched para, got {len(para_unmatched)}'
    assert any(r.first_failing_constraint == 'SHELF_LIFE' for r in para_unmatched[0].candidate_rejections), f'Expected SHELF_LIFE, got {[r.first_failing_constraint for r in para_unmatched[0].candidate_rejections]}'
    print('PASS: #11 Shelf-life rejection Paracetamol')

    # Sparse series at F-F Ondansetron
    fc_ondan = res.forecasts[(ff, ondan)]
    assert fc_ondan.sufficient_data is False, f'Expected sufficient_data=False, got {fc_ondan.sufficient_data}'
    assert fc_ondan.confidence == 'low', f'Expected confidence=low, got {fc_ondan.confidence}'
    print('PASS: #12 Sparse series Ondansetron at F-F')

    # What-if check
    sim = run_simulation(
        snap,
        Scenario(consumption_multipliers=[ConsumptionMultiplierItem(multiplier=1.4, facility_id=fa, medicine_id=amox)]),
        res,
    )
    assert len(sim.changed_items) >= 1, f'Expected >= 1 changed item, got {len(sim.changed_items)}'
    print('PASS: #13 What-if simulation')

    print('\n=== ALL 13 TESTS PASSED ===')
finally:
    db.close()