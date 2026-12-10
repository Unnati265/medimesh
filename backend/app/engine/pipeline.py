from dataclasses import dataclass, field
from datetime import date
import math
from typing import Dict, List, Optional, Tuple

from app.engine.domain import (
    BatchRecord,
    CommittedTransferArrival,
    OpenPORecord,
    Scenario,
    Snapshot,
    SupplierMedicineInfo,
)
from app.engine.expiry import BatchExpiryItem, classify_and_analyze_expiry
from app.engine.forecast import ForecastResult, forecast_series
from app.engine.procurement import ProcurementRecommendation, compute_procurement
from app.engine.projection import PairProjection, ScheduledArrival, project_pair
from app.engine.redistribution import (
    RedistributionOutput,
    RedistributionProposal,
    UnmatchedShortage,
    compute_redistribution,
)
from app.engine.risk import RISK_RANK, RiskAssessment, RiskDriver, assess_risk
from app.engine.surplus import SurplusRecord, identify_surplus


@dataclass
class NetworkKPIs:
    total_pairs: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    overstock_count: int
    pairs_at_risk: int  # CRITICAL + HIGH
    wastage_at_risk_units_before: float
    wastage_at_risk_value_before: float
    wastage_at_risk_units_after: float
    wastage_at_risk_value_after: float
    expired_quarantine_units: int
    expired_quarantine_value: float
    surplus_redistributable_units: int
    surplus_redistributable_value: float
    proposals_count: int
    unmatched_shortages_count: int
    shortages_averted_count: int
    service_level_before_pct: float  # % pairs with no stockout in 14 days
    service_level_after_pct: float
    procurement_cost_avoided: float
    aggregate_model_wape: Optional[float]
    aggregate_naive_wape: Optional[float]


@dataclass
class PipelineResult:
    as_of_date: date
    data_version: int
    forecasts: Dict[Tuple[int, int], ForecastResult]
    baseline_projections: Dict[Tuple[int, int], PairProjection]
    baseline_risks: Dict[Tuple[int, int], RiskAssessment]
    baseline_expiry: Dict[Tuple[int, int], List[BatchExpiryItem]]
    surpluses: Dict[Tuple[int, int], SurplusRecord]
    redistribution: RedistributionOutput
    after_projections: Dict[Tuple[int, int], PairProjection]
    after_risks: Dict[Tuple[int, int], RiskAssessment]
    after_expiry: Dict[Tuple[int, int], List[BatchExpiryItem]]
    procurement: List[ProcurementRecommendation]
    kpis: NetworkKPIs
    override_violations: List[str] = field(default_factory=list)


def _compute_lead_time_eff(
    open_pos: List[OpenPORecord],
    supplier_options: List[SupplierMedicineInfo],
    as_of_date: date,
    supplier_delay_map: Dict[Tuple[Optional[int], Optional[int]], int],
    medicine_id: int,
) -> Tuple[float, bool]:
    delayed = False
    if open_pos:
        etas = []
        for po in open_pos:
            extra = (
                supplier_delay_map.get((po.supplier_id, medicine_id), 0)
                + supplier_delay_map.get((po.supplier_id, None), 0)
                + supplier_delay_map.get((None, medicine_id), 0)
                + supplier_delay_map.get((None, None), 0)
            )
            if extra > 0:
                delayed = True
            etas.append(max(1.0, float((po.expected_date - as_of_date).days + extra)))
        return min(etas), delayed

    if supplier_options:
        # Preferred supplier = lowest unit price primary option
        preferred = min(supplier_options, key=lambda s: (s.unit_price, s.lead_time_days, s.supplier_id))
        extra = (
            supplier_delay_map.get((preferred.supplier_id, medicine_id), 0)
            + supplier_delay_map.get((preferred.supplier_id, None), 0)
            + supplier_delay_map.get((None, medicine_id), 0)
            + supplier_delay_map.get((None, None), 0)
        )
        if extra > 0:
            delayed = True
        return float(preferred.lead_time_days + extra), delayed

    return 7.0, False


def run_pipeline(
    snapshot: Snapshot,
    *,
    disable_auto_redistribution: bool = False,
    consumption_multipliers: Optional[List] = None,
    supplier_delay_map: Optional[Dict[Tuple[Optional[int], Optional[int]], int]] = None,
    extra_forced_proposals: Optional[List[RedistributionProposal]] = None,
    override_violations: Optional[List[str]] = None,
) -> PipelineResult:
    params = snapshot.params
    delay_map = supplier_delay_map or {}

    # Group inputs by (facility_id, medicine_id)
    batches_by_pair: Dict[Tuple[int, int], List[BatchRecord]] = {}
    for b in snapshot.batches:
        batches_by_pair.setdefault((b.facility_id, b.medicine_id), []).append(b)

    transfers_by_pair: Dict[Tuple[int, int], List[CommittedTransferArrival]] = {}
    for tr in snapshot.committed_transfers:
        transfers_by_pair.setdefault((tr.receiver_facility_id, tr.medicine_id), []).append(tr)

    pos_by_pair: Dict[Tuple[int, int], List[OpenPORecord]] = {}
    for po in snapshot.open_pos:
        pos_by_pair.setdefault((po.facility_id, po.medicine_id), []).append(po)

    sm_by_med: Dict[int, List[SupplierMedicineInfo]] = {}
    for sm in snapshot.supplier_medicines:
        sm_by_med.setdefault(sm.medicine_id, []).append(sm)

    # All active pairs
    active_fids = sorted(fid for fid, f in snapshot.facilities.items() if f.is_active)
    all_pairs = [(fid, mid) for fid in active_fids for mid in sorted(snapshot.medicines.keys())]

    # 1. Forecast
    forecasts: Dict[Tuple[int, int], ForecastResult] = {}
    for fid, mid in all_pairs:
        pts = snapshot.consumption.get((fid, mid), [])
        fc = forecast_series(
            facility_id=fid,
            medicine_id=mid,
            points=pts,
            as_of_date=snapshot.as_of_date,
            horizon_days=params.horizon_days,
            min_forecast_days=params.min_forecast_days,
        )
        # Apply scenario consumption multipliers if present
        if consumption_multipliers:
            mu = list(fc.mu_daily)
            for cm in consumption_multipliers:
                if (cm.facility_id is None or cm.facility_id == fid) and (
                    cm.medicine_id is None or cm.medicine_id == mid
                ):
                    start_idx = max(0, cm.start_day - 1)
                    end_idx = min(params.horizon_days, start_idx + max(1, cm.duration_days))
                    for i in range(start_idx, end_idx):
                        mu[i] = max(0.0, mu[i] * cm.multiplier)
            fc.mu_daily = mu
            if mu:
                fc.mean_demand = sum(mu[:14]) / min(14, len(mu))
        forecasts[(fid, mid)] = fc

    # 2. Baseline projections, expiry, risk, surplus
    baseline_projections: Dict[Tuple[int, int], PairProjection] = {}
    baseline_expiry: Dict[Tuple[int, int], List[BatchExpiryItem]] = {}
    baseline_risks: Dict[Tuple[int, int], RiskAssessment] = {}
    surpluses: Dict[Tuple[int, int], SurplusRecord] = {}

    for pair in all_pairs:
        fid, mid = pair
        med = snapshot.medicines[mid]
        fc = forecasts[pair]
        pair_pos = pos_by_pair.get(pair, [])
        sm_opts = sm_by_med.get(mid, [])
        l_eff, po_delayed = _compute_lead_time_eff(
            pair_pos, sm_opts, snapshot.as_of_date, delay_map, mid
        )

        # Shift PO expected dates if scenario has supplier delay
        shifted_pos = []
        for po in pair_pos:
            extra = (
                delay_map.get((po.supplier_id, mid), 0)
                + delay_map.get((po.supplier_id, None), 0)
                + delay_map.get((None, mid), 0)
                + delay_map.get((None, None), 0)
            )
            if extra != 0:
                from datetime import timedelta

                shifted_pos.append(
                    OpenPORecord(
                        po_id=po.po_id,
                        facility_id=po.facility_id,
                        supplier_id=po.supplier_id,
                        medicine_id=po.medicine_id,
                        qty=po.qty,
                        unit_price=po.unit_price,
                        expected_date=po.expected_date + timedelta(days=extra),
                        status=po.status,
                        is_emergency=po.is_emergency,
                    )
                )
            else:
                shifted_pos.append(po)

        proj = project_pair(
            facility_id=fid,
            medicine_id=mid,
            as_of_date=snapshot.as_of_date,
            horizon_days=params.horizon_days,
            batches=batches_by_pair.get(pair, []),
            committed_outgoing_by_batch=snapshot.committed_outgoing_by_batch,
            mu_daily=fc.mu_daily,
            sigma=fc.sigma,
            lead_time_eff_days=l_eff,
            open_pos=shifted_pos,
            committed_transfers=transfers_by_pair.get(pair, []),
            typical_shelf_life_days=med.typical_shelf_life_days,
        )
        baseline_projections[pair] = proj

        exp_items = classify_and_analyze_expiry(
            snapshot.as_of_date,
            batches_by_pair.get(pair, []),
            proj,
            sm_opts,
        )
        baseline_expiry[pair] = exp_items
        total_wastage = sum(e.wastage_qty_p50 for e in exp_items if e.expiry_class != "EXPIRED")

        rk = assess_risk(
            fid,
            med,
            fc,
            proj,
            total_wastage,
            po_delayed=po_delayed,
            horizon_days=params.horizon_days,
        )
        baseline_risks[pair] = rk

        sr = identify_surplus(
            fid,
            med,
            snapshot.as_of_date,
            params,
            fc,
            proj,
            rk,
            batches_by_pair.get(pair, []),
            snapshot.committed_outgoing_by_batch,
            exp_items,
        )
        surpluses[pair] = sr

    # 3. Redistribution
    vehicles_list = list(snapshot.vehicles.values())
    if disable_auto_redistribution:
        redist = RedistributionOutput(
            proposals=list(extra_forced_proposals or []),
            unmatched_shortages=[],
            donor_extra_outgoing_by_batch={},
            receiver_extra_arrivals={},
        )
    else:
        redist = compute_redistribution(
            as_of_date=snapshot.as_of_date,
            data_version=snapshot.data_version,
            params=params,
            facilities=snapshot.facilities,
            medicines=snapshot.medicines,
            vehicles=vehicles_list,
            forecasts=forecasts,
            projections=baseline_projections,
            risks=baseline_risks,
            surpluses=surpluses,
            expiry_by_pair=baseline_expiry,
            batches_by_pair=batches_by_pair,
            committed_outgoing_by_batch=snapshot.committed_outgoing_by_batch,
            committed_transfers_by_pair=transfers_by_pair,
            open_pos_by_pair=pos_by_pair,
        )
        if extra_forced_proposals:
            redist.proposals.extend(extra_forced_proposals)

    # Link proposals back to expiry items and risk drivers
    prop_by_batch: Dict[int, str] = {}
    donor_available_meds: Dict[Tuple[int, int], bool] = {}
    for prop in redist.proposals:
        donor_available_meds[(prop.receiver_facility_id, prop.medicine_id)] = True
        for b in prop.batches:
            prop_by_batch[b.batch_id] = prop.proposal_key
        # Also apply any forced proposal deltas if disable_auto_redistribution was set
        if disable_auto_redistribution:
            arr_day = max(1, int(math.ceil(prop.eta_days)))
            for b in prop.batches:
                redist.donor_extra_outgoing_by_batch[b.batch_id] = (
                    redist.donor_extra_outgoing_by_batch.get(b.batch_id, 0) + b.qty
                )
                redist.receiver_extra_arrivals.setdefault((prop.receiver_facility_id, prop.medicine_id), []).append(
                    ScheduledArrival(
                        day=arr_day,
                        qty=float(b.qty),
                        expiry_date=b.expiry_date,
                        batch_id=-50000 - b.batch_id,
                        batch_no=b.batch_no,
                        unit_cost=snapshot.medicines[prop.medicine_id].unit_cost,
                        source="proposal",
                    )
                )

    unmatched_map: Dict[Tuple[int, int], UnmatchedShortage] = {
        (u.facility_id, u.medicine_id): u for u in redist.unmatched_shortages
    }

    for pair in all_pairs:
        rk = baseline_risks[pair]
        if pair in donor_available_meds:
            rk.drivers.append(
                RiskDriver(
                    code="DONOR_AVAILABLE",
                    label="Feasible network donor transfer identified",
                    measured_value="Proposal ready",
                    threshold="All constraints pass",
                    severity="info",
                )
            )
        elif pair in unmatched_map:
            u = unmatched_map[pair]
            first_reason = u.candidate_rejections[0].reason if u.candidate_rejections else "No surplus in network"
            rk.drivers.append(
                RiskDriver(
                    code="NO_FEASIBLE_DONOR",
                    label="No feasible redistribution transfer available",
                    measured_value=first_reason[:80],
                    threshold="ETA & shelf-life feasible",
                    severity="critical",
                )
            )

        for e in baseline_expiry[pair]:
            if e.batch_id in prop_by_batch:
                e.linked_proposal_key = prop_by_batch[e.batch_id]
                if e.wastage_qty_p50 > 1e-6:
                    e.recommended_action = "REDISTRIBUTE"
                    e.action_detail = (
                        f"Linked to transfer proposal {e.linked_proposal_key} to avert expiry wastage."
                    )

    # 4. Re-project all pairs with proposals applied
    after_outgoing = dict(snapshot.committed_outgoing_by_batch)
    for bid, q in redist.donor_extra_outgoing_by_batch.items():
        after_outgoing[bid] = after_outgoing.get(bid, 0) + q

    after_projections: Dict[Tuple[int, int], PairProjection] = {}
    after_expiry: Dict[Tuple[int, int], List[BatchExpiryItem]] = {}
    after_risks: Dict[Tuple[int, int], RiskAssessment] = {}
    proposed_inbound_qty_by_pair: Dict[Tuple[int, int], int] = {}

    for pair in all_pairs:
        fid, mid = pair
        med = snapshot.medicines[mid]
        fc = forecasts[pair]
        extra_arrs = redist.receiver_extra_arrivals.get(pair, [])
        proposed_inbound_qty_by_pair[pair] = int(round(sum(a.qty for a in extra_arrs)))

        proj_after = project_pair(
            facility_id=fid,
            medicine_id=mid,
            as_of_date=snapshot.as_of_date,
            horizon_days=params.horizon_days,
            batches=batches_by_pair.get(pair, []),
            committed_outgoing_by_batch=after_outgoing,
            mu_daily=fc.mu_daily,
            sigma=fc.sigma,
            lead_time_eff_days=baseline_risks[pair].lead_time_eff_days,
            open_pos=pos_by_pair.get(pair, []),
            committed_transfers=transfers_by_pair.get(pair, []),
            typical_shelf_life_days=med.typical_shelf_life_days,
            extra_arrivals=extra_arrs,
        )
        after_projections[pair] = proj_after
        exp_after = classify_and_analyze_expiry(
            snapshot.as_of_date,
            batches_by_pair.get(pair, []),
            proj_after,
            sm_by_med.get(mid, []),
        )
        after_expiry[pair] = exp_after
        wastage_after = sum(e.wastage_qty_p50 for e in exp_after if e.expiry_class != "EXPIRED")
        after_risks[pair] = assess_risk(
            fid,
            med,
            fc,
            proj_after,
            wastage_after,
            horizon_days=params.horizon_days,
        )

    # 5. Procurement (baseline vs after)
    procurement_recs, procurement_cost_avoided = compute_procurement(
        as_of_date=snapshot.as_of_date,
        data_version=snapshot.data_version,
        params=params,
        facilities=snapshot.facilities,
        medicines=snapshot.medicines,
        suppliers=snapshot.suppliers,
        supplier_medicines=snapshot.supplier_medicines,
        forecasts=forecasts,
        baseline_projections=baseline_projections,
        after_projections=after_projections,
        expiry_by_pair=after_expiry,
        proposed_inbound_by_pair=proposed_inbound_qty_by_pair,
        supplier_delay_days_map=delay_map,
    )

    # 6. Network KPIs
    critical_cnt = sum(1 for r in baseline_risks.values() if r.risk_class == "CRITICAL")
    high_cnt = sum(1 for r in baseline_risks.values() if r.risk_class == "HIGH")
    medium_cnt = sum(1 for r in baseline_risks.values() if r.risk_class == "MEDIUM")
    low_cnt = sum(1 for r in baseline_risks.values() if r.risk_class == "LOW")
    overstock_cnt = sum(1 for r in baseline_risks.values() if r.is_overstock)

    wastage_u_before = 0.0
    wastage_v_before = 0.0
    expired_u = 0
    expired_v = 0.0
    for items in baseline_expiry.values():
        for e in items:
            if e.expiry_class == "EXPIRED":
                expired_u += e.qty_on_hand
                expired_v += e.wastage_value_p50
            elif e.wastage_qty_p50 > 1e-6:
                wastage_u_before += e.wastage_qty_p50
                wastage_v_before += e.wastage_value_p50

    wastage_u_after = 0.0
    wastage_v_after = 0.0
    for items in after_expiry.values():
        for e in items:
            if e.expiry_class != "EXPIRED" and e.wastage_qty_p50 > 1e-6:
                wastage_u_after += e.wastage_qty_p50
                wastage_v_after += e.wastage_value_p50

    surplus_u = sum(s.transferable_surplus_qty for s in surpluses.values())
    surplus_v = sum(s.transferable_value for s in surpluses.values())

    no_stockout_14_before = sum(
        1 for r in baseline_risks.values() if (r.p50_stockout_days is None or r.p50_stockout_days > 14.0)
    )
    no_stockout_14_after = sum(
        1 for r in after_risks.values() if (r.p50_stockout_days is None or r.p50_stockout_days > 14.0)
    )
    total_pairs = max(1, len(all_pairs))

    shortages_averted = sum(
        1
        for pair in all_pairs
        if RISK_RANK[baseline_risks[pair].risk_class] >= RISK_RANK["HIGH"]
        and RISK_RANK[after_risks[pair].risk_class] < RISK_RANK[baseline_risks[pair].risk_class]
    )

    total_actual_bt = sum(fc.backtest.actual_sum for fc in forecasts.values() if fc.backtest.eligible)
    total_model_err = sum(fc.backtest.model_abs_error for fc in forecasts.values() if fc.backtest.eligible)
    total_naive_err = sum(fc.backtest.naive_abs_error for fc in forecasts.values() if fc.backtest.eligible)
    agg_model_wape = (total_model_err / total_actual_bt) if total_actual_bt > 1e-9 else None
    agg_naive_wape = (total_naive_err / total_actual_bt) if total_actual_bt > 1e-9 else None

    kpis = NetworkKPIs(
        total_pairs=len(all_pairs),
        critical_count=critical_cnt,
        high_count=high_cnt,
        medium_count=medium_cnt,
        low_count=low_cnt,
        overstock_count=overstock_cnt,
        pairs_at_risk=critical_cnt + high_cnt,
        wastage_at_risk_units_before=round(wastage_u_before, 2),
        wastage_at_risk_value_before=round(wastage_v_before, 2),
        wastage_at_risk_units_after=round(wastage_u_after, 2),
        wastage_at_risk_value_after=round(wastage_v_after, 2),
        expired_quarantine_units=expired_u,
        expired_quarantine_value=round(expired_v, 2),
        surplus_redistributable_units=surplus_u,
        surplus_redistributable_value=round(surplus_v, 2),
        proposals_count=len(redist.proposals),
        unmatched_shortages_count=len(redist.unmatched_shortages),
        shortages_averted_count=shortages_averted,
        service_level_before_pct=round(100.0 * no_stockout_14_before / total_pairs, 1),
        service_level_after_pct=round(100.0 * no_stockout_14_after / total_pairs, 1),
        procurement_cost_avoided=round(procurement_cost_avoided, 2),
        aggregate_model_wape=round(agg_model_wape, 4) if agg_model_wape is not None else None,
        aggregate_naive_wape=round(agg_naive_wape, 4) if agg_naive_wape is not None else None,
    )

    return PipelineResult(
        as_of_date=snapshot.as_of_date,
        data_version=snapshot.data_version,
        forecasts=forecasts,
        baseline_projections=baseline_projections,
        baseline_risks=baseline_risks,
        baseline_expiry=baseline_expiry,
        surpluses=surpluses,
        redistribution=redist,
        after_projections=after_projections,
        after_risks=after_risks,
        after_expiry=after_expiry,
        procurement=procurement_recs,
        kpis=kpis,
        override_violations=list(override_violations or []),
    )
