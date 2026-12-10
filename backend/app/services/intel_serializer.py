from typing import List
from app.engine.domain import Snapshot
from app.engine.expiry import BatchExpiryItem
from app.engine.pipeline import NetworkKPIs, PipelineResult
from app.engine.projection import PairProjection
from app.engine.redistribution import RedistributionProposal, UnmatchedShortage
from app.schemas.intel import (
    CandidateRejectionOut,
    ConstraintCheckOut,
    ExpiryBatchRowOut,
    KPIOut,
    ProcurementRecOut,
    ProjectionPointOut,
    ProposalBatchOut,
    RedistributionProposalOut,
    RiskDriverOut,
    RiskRowOut,
    UnmatchedShortageOut,
)


def serialize_kpis(k: NetworkKPIs) -> KPIOut:
    return KPIOut(**k.__dict__)


def serialize_risk_row(snap: Snapshot, res: PipelineResult, fid: int, mid: int) -> RiskRowOut:
    pair = (fid, mid)
    fac = snap.facilities[fid]
    med = snap.medicines[mid]
    rk = res.baseline_risks[pair]
    proj = res.baseline_projections[pair]
    fc = res.forecasts[pair]
    return RiskRowOut(
        facility_id=fid,
        facility_code=fac.code,
        facility_name=fac.name,
        facility_tier=fac.tier,
        medicine_id=mid,
        medicine_code=med.code,
        medicine_name=med.name,
        ved_class=med.ved_class,
        cold_chain_required=med.cold_chain_required,
        unit_label=med.unit_label,
        usable_stock=proj.usable_stock_now,
        mean_daily_demand=round(fc.mean_demand, 2),
        trend_pct=round(fc.trend_pct * 100, 1),
        confidence=fc.confidence,
        risk_class=rk.risk_class,
        is_overstock=rk.is_overstock,
        risk_score=rk.risk_score,
        p50_stockout_days=round(rk.p50_stockout_days, 2) if rk.p50_stockout_days is not None else None,
        p90_stockout_days=round(rk.p90_stockout_days, 2) if rk.p90_stockout_days is not None else None,
        p10_stockout_days=round(rk.p10_stockout_days, 2) if rk.p10_stockout_days is not None else None,
        lead_time_eff_days=round(rk.lead_time_eff_days, 1),
        stockout_prob_in_lead=round(rk.stockout_prob_in_lead, 4),
        drivers=[
            RiskDriverOut(
                code=d.code,
                label=d.label,
                measured_value=d.measured_value,
                threshold=d.threshold,
                severity=d.severity,
            )
            for d in rk.drivers
        ],
    )


def serialize_proposal(snap: Snapshot, p: RedistributionProposal) -> RedistributionProposalOut:
    don = snap.facilities[p.donor_facility_id]
    rec = snap.facilities[p.receiver_facility_id]
    med = snap.medicines[p.medicine_id]
    return RedistributionProposalOut(
        proposal_key=p.proposal_key,
        medicine_id=p.medicine_id,
        medicine_code=med.code,
        medicine_name=med.name,
        unit_label=med.unit_label,
        cold_chain_required=med.cold_chain_required,
        donor_facility_id=p.donor_facility_id,
        donor_code=don.code,
        donor_name=don.name,
        receiver_facility_id=p.receiver_facility_id,
        receiver_code=rec.code,
        receiver_name=rec.name,
        qty=p.qty,
        batches=[
            ProposalBatchOut(
                batch_id=b.batch_id,
                batch_no=b.batch_no,
                qty=b.qty,
                expiry_date=b.expiry_date,
                wastage_avoided_qty=round(b.wastage_avoided_qty, 2),
            )
            for b in p.batches
        ],
        vehicle_id=p.vehicle_id,
        vehicle_name=p.vehicle_name,
        distance_km=p.distance_km,
        transit_hours=p.transit_hours,
        eta_days=p.eta_days,
        trips=p.trips,
        transport_cost=p.transport_cost,
        edge_score=p.edge_score,
        constraints=[
            ConstraintCheckOut(
                name=c.name,
                passed=c.passed,
                measured=c.measured,
                threshold=c.threshold,
                detail=c.detail,
            )
            for c in p.constraints
        ],
        receiver_before_p50=round(p.receiver_before_p50, 2) if p.receiver_before_p50 is not None else None,
        receiver_after_p50=round(p.receiver_after_p50, 2) if p.receiver_after_p50 is not None else None,
        receiver_before_prob=p.receiver_before_prob,
        receiver_after_prob=p.receiver_after_prob,
        receiver_before_risk=p.receiver_before_risk,
        receiver_after_risk=p.receiver_after_risk,
        donor_before_risk=p.donor_before_risk,
        donor_after_risk=p.donor_after_risk,
        donor_after_prob=p.donor_after_prob,
        wastage_avoided_units=p.wastage_avoided_units,
        wastage_avoided_value=p.wastage_avoided_value,
        is_expiry_driven=p.is_expiry_driven,
    )


def serialize_unmatched(snap: Snapshot, u: UnmatchedShortage) -> UnmatchedShortageOut:
    fac = snap.facilities[u.facility_id]
    med = snap.medicines[u.medicine_id]
    return UnmatchedShortageOut(
        facility_id=u.facility_id,
        facility_code=fac.code,
        facility_name=fac.name,
        medicine_id=u.medicine_id,
        medicine_code=med.code,
        medicine_name=med.name,
        remaining_need_qty=u.remaining_need_qty,
        p50_stockout_days=round(u.p50_stockout_days, 2) if u.p50_stockout_days is not None else None,
        lead_time_eff_days=round(u.lead_time_eff_days, 1),
        risk_class=u.risk_class,
        candidate_rejections=[
            CandidateRejectionOut(
                donor_facility_id=r.donor_facility_id,
                donor_code=r.donor_code,
                donor_name=r.donor_name,
                first_failing_constraint=r.first_failing_constraint,
                reason=r.reason,
                constraints=[
                    ConstraintCheckOut(
                        name=c.name,
                        passed=c.passed,
                        measured=c.measured,
                        threshold=c.threshold,
                        detail=c.detail,
                    )
                    for c in r.constraints
                ],
            )
            for r in u.candidate_rejections
        ],
    )


def serialize_expiry_item(snap: Snapshot, e: BatchExpiryItem) -> ExpiryBatchRowOut:
    fac = snap.facilities[e.facility_id]
    med = snap.medicines[e.medicine_id]
    return ExpiryBatchRowOut(
        batch_id=e.batch_id,
        facility_id=e.facility_id,
        facility_code=fac.code,
        facility_name=fac.name,
        medicine_id=e.medicine_id,
        medicine_code=med.code,
        medicine_name=med.name,
        unit_label=med.unit_label,
        batch_no=e.batch_no,
        expiry_date=e.expiry_date,
        days_to_expiry=e.days_to_expiry,
        qty_on_hand=e.qty_on_hand,
        unit_cost=e.unit_cost,
        consumable_before_expiry=round(e.consumable_before_expiry, 1),
        wastage_qty_p50=round(e.wastage_qty_p50, 1),
        wastage_value_p50=round(e.wastage_value_p50, 2),
        wastage_qty_p10=round(e.wastage_qty_p10, 1),
        wastage_value_p10=round(e.wastage_value_p10, 2),
        expiry_class=e.expiry_class,
        recommended_action=e.recommended_action,
        action_detail=e.action_detail,
        linked_proposal_key=e.linked_proposal_key,
    )


def serialize_projection_points(proj: PairProjection) -> List[ProjectionPointOut]:
    out: List[ProjectionPointOut] = []
    for p10, p50, p90 in zip(proj.p10.daily, proj.p50.daily, proj.p90.daily):
        out.append(
            ProjectionPointOut(
                day=p50.day,
                date=p50.date,
                p10_stock=round(p10.closing_stock, 2),
                p50_stock=round(p50.closing_stock, 2),
                p90_stock=round(p90.closing_stock, 2),
                arrivals_qty=round(p50.arrivals_qty, 2),
                expired_qty=round(p50.expired_qty, 2),
                demand_p50=round(p50.demand_qty, 2),
            )
        )
    return out


def serialize_procurement_rec(snap: Snapshot, r) -> ProcurementRecOut:
    fac = snap.facilities[r.facility_id]
    med = snap.medicines[r.medicine_id]
    return ProcurementRecOut(
        recommendation_key=r.recommendation_key,
        facility_id=r.facility_id,
        facility_code=fac.code,
        facility_name=fac.name,
        medicine_id=r.medicine_id,
        medicine_code=med.code,
        medicine_name=med.name,
        unit_label=med.unit_label,
        supplier_id=r.supplier_id,
        supplier_name=r.supplier_name,
        recommended_qty=r.recommended_qty,
        unit_price=r.unit_price,
        total_cost=r.total_cost,
        is_emergency=r.is_emergency,
        effective_lead_days=r.effective_lead_days,
        order_by_date=r.order_by_date,
        urgency=r.urgency,
        gap_days=r.gap_days,
        rop=r.rop,
        order_up_to=r.order_up_to,
        inventory_position=r.inventory_position,
        baseline_qty=r.baseline_qty,
        baseline_cost=r.baseline_cost,
        baseline_urgency=r.baseline_urgency,
        baseline_gap_days=r.baseline_gap_days,
        qty_avoided_by_redistribution=r.qty_avoided_by_redistribution,
        cost_avoided_by_redistribution=r.cost_avoided_by_redistribution,
        reason_codes=r.reason_codes,
    )
