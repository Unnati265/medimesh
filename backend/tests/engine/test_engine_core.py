import copy
from datetime import date, timedelta
import math

from app.engine.domain import (
    BatchRecord,
    CommittedTransferArrival,
    DailyPoint,
    EngineParams,
    FacilityInfo,
    MedicineInfo,
    Scenario,
    Snapshot,
    SupplierInfo,
    SupplierMedicineInfo,
    VehicleInfo,
)
from app.engine.forecast import forecast_series
from app.engine.pipeline import run_pipeline
from app.engine.procurement import compute_procurement
from app.engine.projection import normal_cdf, project_pair
from app.engine.redistribution import compute_redistribution
from app.engine.risk import assess_risk
from app.engine.simulation import run_simulation
from app.engine.surplus import identify_surplus
from app.engine.expiry import classify_and_analyze_expiry


def _base_med(cold_chain: bool = False, ved: str = "E", mult: int = 5, min_sl: int = 30) -> MedicineInfo:
    return MedicineInfo(
        id=1,
        code="M1",
        name="TestMed",
        strength="500mg",
        form="Tab",
        unit_label="pack",
        ved_class=ved,
        cold_chain_required=cold_chain,
        unit_cost=100.0,
        weight_per_unit_kg=0.2,
        transfer_multiple=mult,
        min_remaining_shelf_life_days=min_sl,
        typical_shelf_life_days=365,
    )


def _base_fac(fid: int, code: str, lat: float, lon: float, cold: bool = True) -> FacilityInfo:
    return FacilityInfo(
        id=fid,
        code=code,
        name=f"Fac {code}",
        tier="CHC",
        district="Mysuru",
        latitude=lat,
        longitude=lon,
        storage_capacity_units=5000,
        cold_chain_capable=cold,
        operating_days_per_week=6,
    )


def test_fefo_expiry_and_exact_stockout():
    as_of = date(2026, 12, 10)
    batches = [
        # Already expired on as_of -> quarantined/excluded
        BatchRecord(1, 1, 1, "B0", as_of - timedelta(days=100), as_of, 10, 10, 100.0, as_of - timedelta(days=50), "active"),
        # Expires after day 2 (usable on day 1 & 2, removed start of day 3)
        BatchRecord(2, 1, 1, "B1", as_of - timedelta(days=100), as_of + timedelta(days=2), 10, 5, 100.0, as_of - timedelta(days=40), "active"),
        # Expires later, has 4 units
        BatchRecord(3, 1, 1, "B2", as_of - timedelta(days=100), as_of + timedelta(days=30), 10, 4, 100.0, as_of - timedelta(days=10), "active"),
    ]
    # Demand = 2/day: Day 1 takes 2 from B1 (rem 3); Day 2 takes 2 from B1 (rem 1);
    # Start of Day 3: B1 (1 unit) expires! B2 has 4 units. Day 3 takes 2 from B2 (rem 2).
    # Day 4 takes 2 from B2 (rem 0). Day 5 opens with 0 -> unmet! Stockout = 4.0 days!
    proj = project_pair(
        facility_id=1,
        medicine_id=1,
        as_of_date=as_of,
        horizon_days=30,
        batches=batches,
        committed_outgoing_by_batch={},
        mu_daily=[2.0] * 30,
        sigma=0.2,
        lead_time_eff_days=7.0,
        open_pos=[],
        committed_transfers=[],
        typical_shelf_life_days=365,
    )
    assert proj.expired_quarantine_qty == 10
    assert proj.usable_stock_now == 9
    assert math.isclose(proj.p50.batch_outcomes[2].wastage_qty, 1.0, abs_tol=1e-6)
    assert math.isclose(proj.p50.stockout_time_days, 4.0, abs_tol=1e-6)


def test_forecast_linear_weekday_outlier_and_insufficient():
    as_of = date(2026, 12, 10)
    # 90-day linear upward trend with an outlier spike
    pts = []
    for i in range(90):
        d = as_of - timedelta(days=89 - i)
        val = int(round(10 + 0.1 * i))
        if i == 40:
            val = 200  # massive outlier
        pts.append(DailyPoint(date=d, qty_dispensed=val))

    fc = forecast_series(1, 1, pts, as_of, horizon_days=14, min_forecast_days=28)
    assert fc.sufficient_data is True
    assert fc.confidence in ("medium", "high")
    assert abs(sum(fc.weekday_weights) / 7.0 - 1.0) < 1e-6
    # Outlier at index 40 should have been capped well below 200
    assert fc.history_cleaned[40] < 50
    # Forecast around day 90 (~19/day) should stay in plausible range 14..24
    assert 14.0 <= fc.mu_daily[0] <= 24.0

    # Insufficient data (< 28 days)
    short_pts = [DailyPoint(date=as_of - timedelta(days=i), qty_dispensed=3) for i in range(10)]
    fc_short = forecast_series(1, 1, short_pts, as_of, horizon_days=14, min_forecast_days=28)
    assert fc_short.sufficient_data is False
    assert fc_short.confidence == "low"
    assert math.isclose(fc_short.mu_daily[0], 3.0, abs_tol=1e-6)


def test_normal_cdf_and_risk_boundaries():
    assert math.isclose(normal_cdf(0.0), 0.5, abs_tol=1e-6)
    assert math.isclose(normal_cdf(1.96), 0.975, abs_tol=1e-3)

    as_of = date(2026, 12, 10)
    med_v = _base_med(ved="V")
    med_e = _base_med(ved="E")

    # Stock 10, demand 2/day -> T = 5.0 days, Lead E = 7.0 days -> V class gets CRITICAL (T < E and T <= 7)
    batches = [BatchRecord(1, 1, 1, "B1", as_of - timedelta(days=10), as_of + timedelta(days=120), 20, 10, 100.0, as_of - timedelta(days=5), "active")]
    fc = forecast_series(1, 1, [DailyPoint(as_of - timedelta(days=i), 2) for i in range(60)], as_of, 60, 28)
    proj = project_pair(1, 1, as_of, 60, batches, {}, fc.mu_daily, fc.sigma, 7.0, [], [], 365)

    rk_v = assess_risk(1, med_v, fc, proj, 0.0)
    rk_e = assess_risk(1, med_e, fc, proj, 0.0)
    assert rk_v.risk_class == "CRITICAL"
    assert rk_e.risk_class == "HIGH"
    assert 0.0 <= rk_v.risk_score <= 100.0


def test_redistribution_constraints_individual_rejections():
    as_of = date(2026, 12, 10)
    params = EngineParams()
    # F1 (receiver) at 12.30, 76.29; F2 (donor) at 12.31, 76.65 (~53 km road)
    f1 = _base_fac(1, "F1", 12.30, 76.29, cold=True)
    f2 = _base_fac(2, "F2", 12.31, 76.65, cold=True)
    # F3 far away (> 150 km)
    f3 = _base_fac(3, "F3", 13.80, 77.60, cold=True)
    med = _base_med(cold_chain=False, ved="E", mult=5, min_sl=30)
    sup = SupplierInfo(1, "CMS", False, 7, 0.0)
    sm = [SupplierMedicineInfo(1, 1, 100.0, 7, 10, 5, 0.9, False, 60)]
    ambient_v = VehicleInfo(1, "Van", 400.0, False, 18.0, True, 250.0)

    def _run_case(facs, med_obj, vehs, f1_stock, f2_stock, f2_exp_days, f1_rate=2, f2_rate=2):
        cons = {}
        for i in range(60):
            d = as_of - timedelta(days=i)
            cons.setdefault((1, 1), []).append(DailyPoint(d, f1_rate))
            for fid in facs:
                if fid != 1:
                    cons.setdefault((fid, 1), []).append(DailyPoint(d, f2_rate))
        batches = [BatchRecord(1, 1, 1, "R1", as_of - timedelta(days=20), as_of + timedelta(days=180), 50, f1_stock, 100.0, as_of - timedelta(days=5), "active")]
        bid = 2
        for fid in facs:
            if fid != 1:
                batches.append(BatchRecord(bid, fid, 1, f"D{fid}", as_of - timedelta(days=20), as_of + timedelta(days=f2_exp_days), 200, f2_stock, 100.0, as_of - timedelta(days=5), "active"))
                bid += 1
        snap = Snapshot(
            as_of_date=as_of,
            data_version=1,
            params=params,
            facilities=facs,
            medicines={1: med_obj},
            suppliers={1: sup},
            supplier_medicines=sm,
            vehicles={v.id: v for v in vehs},
            batches=batches,
            consumption=cons,
            committed_transfers=[],
            open_pos=[],
        )
        return run_pipeline(snap)

    # 1. ETA too late: F1 has 1 unit at 10/day (0.1d), ETA ~0.56d -> rejected
    r_eta = _run_case({1: f1, 2: f2}, med, [ambient_v], f1_stock=1, f2_stock=100, f2_exp_days=180, f1_rate=10)
    assert len(r_eta.redistribution.proposals) == 0
    assert r_eta.redistribution.unmatched_shortages[0].candidate_rejections[0].first_failing_constraint == "ETA_SAFETY"

    # 2. Shelf-life too short: F2 batch expires in 20 days (< min 30)
    r_sl = _run_case({1: f1, 2: f2}, med, [ambient_v], f1_stock=4, f2_stock=100, f2_exp_days=20, f1_rate=2)
    assert len(r_sl.redistribution.proposals) == 0
    assert r_sl.redistribution.unmatched_shortages[0].candidate_rejections[0].first_failing_constraint == "SHELF_LIFE"

    # 3. Cold chain without cold-chain vehicle
    med_cc = _base_med(cold_chain=True, ved="V", mult=5, min_sl=30)
    r_cc = _run_case({1: f1, 2: f2}, med_cc, [ambient_v], f1_stock=4, f2_stock=100, f2_exp_days=180, f1_rate=2)
    assert len(r_cc.redistribution.proposals) == 0
    assert r_cc.redistribution.unmatched_shortages[0].candidate_rejections[0].first_failing_constraint == "TRANSPORT_COLD_CHAIN"

    # 4. Max distance exceeded (F3 > 150 km)
    r_dist = _run_case({1: f1, 3: f3}, med, [ambient_v], f1_stock=4, f2_stock=100, f2_exp_days=180, f1_rate=2)
    assert len(r_dist.redistribution.proposals) == 0
    assert r_dist.redistribution.unmatched_shortages[0].candidate_rejections[0].first_failing_constraint == "TRANSPORT_COLD_CHAIN"

    # 5. Capacity exceeded (tiny vehicle 1 kg, mult 5 * 0.2 kg = 1.0 kg ok -> make weight 2 kg/unit -> mult 5 = 10 kg > 2 * 1kg)
    med_heavy = MedicineInfo(1, "M1", "Heavy", "500mg", "Tab", "pack", "E", False, 100.0, 2.0, 5, 30, 365)
    tiny_v = VehicleInfo(1, "Tiny", 1.0, False, 18.0, True, 250.0)
    r_cap = _run_case({1: f1, 2: f2}, med_heavy, [tiny_v], f1_stock=4, f2_stock=100, f2_exp_days=180, f1_rate=2)
    assert len(r_cap.redistribution.proposals) == 0
    assert r_cap.redistribution.unmatched_shortages[0].candidate_rejections[0].first_failing_constraint == "TRANSPORT_COLD_CHAIN"


def test_committed_transfer_not_reproposed_and_sim_immutable():
    as_of = date(2026, 12, 10)
    params = EngineParams()
    f1 = _base_fac(1, "F1", 12.30, 76.29)
    f2 = _base_fac(2, "F2", 12.31, 76.65)
    med = _base_med()
    sup = SupplierInfo(1, "CMS", False, 7, 0.0)
    sm = [SupplierMedicineInfo(1, 1, 100.0, 7, 10, 5, 0.9, False, 60)]
    v = VehicleInfo(1, "Van", 400.0, False, 18.0, True, 250.0)
    cons = {
        (1, 1): [DailyPoint(as_of - timedelta(days=i), 2) for i in range(60)],
        (2, 1): [DailyPoint(as_of - timedelta(days=i), 2) for i in range(60)],
    }
    batches = [
        BatchRecord(1, 1, 1, "R1", as_of - timedelta(days=20), as_of + timedelta(days=180), 50, 4, 100.0, as_of - timedelta(days=5), "active"),
        BatchRecord(2, 2, 1, "D1", as_of - timedelta(days=20), as_of + timedelta(days=180), 150, 120, 100.0, as_of - timedelta(days=5), "active"),
    ]
    snap = Snapshot(as_of, 1, params, {1: f1, 2: f2}, {1: med}, {1: sup}, sm, {1: v}, batches, cons, [], [])
    snap_copy = copy.deepcopy(snap)

    res1 = run_pipeline(snap)
    assert len(res1.redistribution.proposals) == 1
    prop = res1.redistribution.proposals[0]

    # Run simulation -> snapshot must remain unchanged
    from app.engine.domain import ConsumptionMultiplierItem

    sim = run_simulation(snap, Scenario(consumption_multipliers=[ConsumptionMultiplierItem(multiplier=1.4, facility_id=1, medicine_id=1)]), res1)
    assert snap == snap_copy
    assert len(sim.changed_items) >= 1

    # Commit the proposal as an approved transfer -> should not re-propose
    snap_committed = copy.deepcopy(snap)
    snap_committed.committed_transfers.append(
        CommittedTransferArrival(1, 2, 1, 1, 2, prop.qty, as_of + timedelta(days=180), prop.eta_days, "approved")
    )
    snap_committed.committed_outgoing_by_batch[2] = prop.qty
    res2 = run_pipeline(snap_committed)
    assert len(res2.redistribution.proposals) == 0
