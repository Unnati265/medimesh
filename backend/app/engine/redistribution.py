from dataclasses import dataclass, field
from datetime import date, timedelta
import hashlib
import math
from typing import Dict, List, Optional, Tuple

from app.engine.domain import (
    BatchRecord,
    CommittedTransferArrival,
    EngineParams,
    FacilityInfo,
    MedicineInfo,
    OpenPORecord,
    VehicleInfo,
)
from app.engine.expiry import BatchExpiryItem
from app.engine.forecast import ForecastResult
from app.engine.projection import PairProjection, ScheduledArrival, project_pair
from app.engine.risk import RISK_RANK, RiskAssessment, assess_risk, clamp
from app.engine.surplus import SurplusBatchLot, SurplusRecord
from app.engine.transport import evaluate_transport


@dataclass
class ConstraintCheck:
    name: str
    passed: bool
    measured: str
    threshold: str
    detail: str


@dataclass
class ProposalBatchAllocation:
    batch_id: int
    batch_no: str
    qty: int
    expiry_date: date
    wastage_avoided_qty: float


@dataclass
class RedistributionProposal:
    proposal_key: str
    medicine_id: int
    donor_facility_id: int
    receiver_facility_id: int
    qty: int
    batches: List[ProposalBatchAllocation]
    vehicle_id: int
    vehicle_name: str
    distance_km: float
    transit_hours: float
    eta_days: float
    trips: int
    transport_cost: float
    edge_score: float
    constraints: List[ConstraintCheck]
    receiver_before_p50: Optional[float]
    receiver_after_p50: Optional[float]
    receiver_before_prob: float
    receiver_after_prob: float
    receiver_before_risk: str
    receiver_after_risk: str
    donor_before_risk: str
    donor_after_risk: str
    donor_after_prob: float
    wastage_avoided_units: float
    wastage_avoided_value: float
    is_expiry_driven: bool = False


@dataclass
class CandidateRejection:
    donor_facility_id: int
    donor_code: str
    donor_name: str
    first_failing_constraint: str
    reason: str
    constraints: List[ConstraintCheck]


@dataclass
class UnmatchedShortage:
    facility_id: int
    medicine_id: int
    remaining_need_qty: int
    p50_stockout_days: Optional[float]
    lead_time_eff_days: float
    risk_class: str
    candidate_rejections: List[CandidateRejection]


@dataclass
class RedistributionOutput:
    proposals: List[RedistributionProposal]
    unmatched_shortages: List[UnmatchedShortage]
    donor_extra_outgoing_by_batch: Dict[int, int]
    receiver_extra_arrivals: Dict[Tuple[int, int], List[ScheduledArrival]]


def _make_proposal_key(
    donor_id: int,
    receiver_id: int,
    medicine_id: int,
    batches: List[ProposalBatchAllocation],
    qty: int,
    data_version: int,
) -> str:
    batch_sig = ",".join(f"{b.batch_id}:{b.qty}" for b in batches)
    raw = f"{donor_id}|{receiver_id}|{medicine_id}|{batch_sig}|{qty}|{data_version}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _round_up_multiple(val: float, multiple: int) -> int:
    if val <= 0:
        return 0
    m = max(1, multiple)
    return int(math.ceil(val / m) * m)


def _round_down_multiple(val: float, multiple: int) -> int:
    if val <= 0:
        return 0
    m = max(1, multiple)
    return int((math.floor(val) // m) * m)


def compute_redistribution(
    *,
    as_of_date: date,
    data_version: int,
    params: EngineParams,
    facilities: Dict[int, FacilityInfo],
    medicines: Dict[int, MedicineInfo],
    vehicles: List[VehicleInfo],
    forecasts: Dict[Tuple[int, int], ForecastResult],
    projections: Dict[Tuple[int, int], PairProjection],
    risks: Dict[Tuple[int, int], RiskAssessment],
    surpluses: Dict[Tuple[int, int], SurplusRecord],
    expiry_by_pair: Dict[Tuple[int, int], List[BatchExpiryItem]],
    batches_by_pair: Dict[Tuple[int, int], List[BatchRecord]],
    committed_outgoing_by_batch: Dict[int, int],
    committed_transfers_by_pair: Dict[Tuple[int, int], List[CommittedTransferArrival]],
    open_pos_by_pair: Dict[Tuple[int, int], List[OpenPORecord]],
) -> RedistributionOutput:
    proposals: List[RedistributionProposal] = []
    unmatched: List[UnmatchedShortage] = []

    donor_remaining_surplus: Dict[Tuple[int, int], int] = {
        k: v.transferable_surplus_qty for k, v in surpluses.items()
    }
    batch_remaining_avail: Dict[int, int] = {}
    for k, sr in surpluses.items():
        for lot in sr.donor_batches:
            batch_remaining_avail[lot.batch_id] = lot.available_qty

    extra_outgoing_by_batch: Dict[int, int] = {}
    extra_arrivals_by_pair: Dict[Tuple[int, int], List[ScheduledArrival]] = {}

    for med_id, med in sorted(medicines.items()):
        # Check if any facility has wastage risk for this medicine
        has_wastage_donor = any(
            surpluses.get((fid, med_id))
            and surpluses[(fid, med_id)].transferable_surplus_qty > 0
            and any(b.wastage_qty > 1e-6 for b in surpluses[(fid, med_id)].donor_batches)
            for fid in facilities
        )

        # Identify receivers for medicine med_id
        receiver_entries: List[Tuple[int, int, bool]] = []  # (facility_id, need_qty, is_expiry_driven)
        for fid in sorted(facilities.keys()):
            pair = (fid, med_id)
            rk = risks.get(pair)
            proj = projections.get(pair)
            fc = forecasts.get(pair)
            if not rk or not proj or not fc:
                continue

            t50 = rk.p50_stockout_days
            t90 = rk.p90_stockout_days
            e = rk.lead_time_eff_days
            is_shortage = (t50 is not None and t50 < e) or (t90 is not None and t90 < e)
            is_expiry_opp = (not is_shortage) and has_wastage_donor and (rk.risk_class == "MEDIUM")

            if not is_shortage and not is_expiry_opp:
                continue

            z = params.z_for_ved(med.ved_class)
            ss = z * fc.sigma * math.sqrt(max(1.0, e))
            cover_days = int(math.ceil(e + params.review_period_days))
            target = sum(fc.mu_daily[:cover_days]) + ss
            arrivals_total = sum(arr.qty for arr in extra_arrivals_by_pair.get(pair, []))
            ip = proj.usable_stock_now + proj.committed_inbound_qty + proj.open_po_qty + arrivals_total
            raw_need = max(0.0, target - ip)
            need_qty = _round_up_multiple(raw_need, med.transfer_multiple)
            if need_qty > 0:
                receiver_entries.append((fid, need_qty, is_expiry_opp))

        # Process receivers by descending risk score, deterministic tie-breaker
        receiver_entries.sort(
            key=lambda item: (-risks[(item[0], med_id)].risk_score, item[0])
        )

        for rec_fid, initial_need, is_expiry_opp in receiver_entries:
            rec_pair = (rec_fid, med_id)
            rec_fac = facilities[rec_fid]
            rec_fc = forecasts[rec_pair]
            rec_proj_base = projections[rec_pair]
            rec_risk_base = risks[rec_pair]
            remaining_need = initial_need
            rejections: List[CandidateRejection] = []

            # Build candidate donor list (any facility with surplus, or any other facility with stock for diagnostics)
            donor_fids = [
                fid
                for fid in sorted(facilities.keys())
                if fid != rec_fid and (donor_remaining_surplus.get((fid, med_id), 0) > 0 or (projections.get((fid, med_id)) and projections[(fid, med_id)].usable_stock_now > 0))
            ]

            while remaining_need >= med.transfer_multiple:
                best_candidate = None  # tuple(score, -donor_fid, proposal_obj, batch_deductions, arrival_obj)

                for don_fid in donor_fids:
                    don_pair = (don_fid, med_id)
                    don_fac = facilities[don_fid]
                    don_surplus = donor_remaining_surplus.get(don_pair, 0)
                    don_risk = risks.get(don_pair)
                    don_proj = projections.get(don_pair)
                    don_fc = forecasts.get(don_pair)
                    if not don_risk or not don_proj or not don_fc:
                        continue

                    if don_surplus < med.transfer_multiple:
                        # Record diagnostic only if this facility actually holds notable stock and we haven't recorded it
                        if don_proj.usable_stock_now > 0 and not any(r.donor_facility_id == don_fid for r in rejections):
                            rejections.append(
                                CandidateRejection(
                                    donor_facility_id=don_fid,
                                    donor_code=don_fac.code,
                                    donor_name=don_fac.name,
                                    first_failing_constraint="DONOR_SURPLUS",
                                    reason=(
                                        f"{don_fac.code} has no transferable surplus "
                                        f"(usable {don_proj.usable_stock_now}, risk {don_risk.risk_class})"
                                    ),
                                    constraints=[
                                        ConstraintCheck(
                                            name="DONOR_SURPLUS",
                                            passed=False,
                                            measured=f"{don_surplus} units",
                                            threshold=f">= {med.transfer_multiple} units",
                                            detail="Donor usable stock does not exceed retention target safely.",
                                        )
                                    ],
                                )
                            )
                        continue

                    # Evaluate transport first on desired quantity
                    desired_qty = min(remaining_need, don_surplus)
                    desired_qty = _round_down_multiple(desired_qty, med.transfer_multiple)
                    if desired_qty < med.transfer_multiple:
                        continue

                    checks: List[ConstraintCheck] = []
                    tr_eval = evaluate_transport(don_fac, rec_fac, med, desired_qty, vehicles, params)

                    # Constraint 1: Transport & Cold Chain
                    if not tr_eval.feasible or tr_eval.vehicle is None:
                        checks.append(
                            ConstraintCheck(
                                name="TRANSPORT_COLD_CHAIN",
                                passed=False,
                                measured=f"{tr_eval.distance_km:.1f} km",
                                threshold=f"<= {params.max_transfer_distance_km:.0f} km / capable",
                                detail=tr_eval.failure_reason or "Transport infeasible",
                            )
                        )
                        if not any(r.donor_facility_id == don_fid for r in rejections):
                            rejections.append(
                                CandidateRejection(
                                    donor_facility_id=don_fid,
                                    donor_code=don_fac.code,
                                    donor_name=don_fac.name,
                                    first_failing_constraint="TRANSPORT_COLD_CHAIN",
                                    reason=tr_eval.failure_reason or "Transport constraint failed",
                                    constraints=checks,
                                )
                            )
                        continue

                    checks.append(
                        ConstraintCheck(
                            name="TRANSPORT_COLD_CHAIN",
                            passed=True,
                            measured=f"{tr_eval.distance_km:.1f} km ({tr_eval.vehicle.name})",
                            threshold=f"<= {params.max_transfer_distance_km:.0f} km",
                            detail=(
                                f"Cold chain {'verified' if med.cold_chain_required else 'not required'}; "
                                f"capacity {tr_eval.vehicle.capacity_kg:.0f} kg ({tr_eval.trips} trip)"
                            ),
                        )
                    )

                    # Constraint 2: ETA safety
                    current_rec_proj = project_pair(
                        facility_id=rec_fid,
                        medicine_id=med_id,
                        as_of_date=as_of_date,
                        horizon_days=params.horizon_days,
                        batches=batches_by_pair.get(rec_pair, []),
                        committed_outgoing_by_batch=committed_outgoing_by_batch,
                        mu_daily=rec_fc.mu_daily,
                        sigma=rec_fc.sigma,
                        lead_time_eff_days=rec_risk_base.lead_time_eff_days,
                        open_pos=open_pos_by_pair.get(rec_pair, []),
                        committed_transfers=committed_transfers_by_pair.get(rec_pair, []),
                        typical_shelf_life_days=med.typical_shelf_life_days,
                        extra_arrivals=extra_arrivals_by_pair.get(rec_pair, []),
                    )
                    current_rec_risk = assess_risk(
                        rec_fid,
                        med,
                        rec_fc,
                        current_rec_proj,
                        sum(e.wastage_qty_p50 for e in expiry_by_pair.get(rec_pair, [])),
                        horizon_days=params.horizon_days,
                    )
                    rec_t50 = current_rec_proj.p50.stockout_time_days
                    if rec_t50 is not None:
                        eta_limit = rec_t50 - params.eta_safety_margin_days
                        if tr_eval.eta_days > eta_limit:
                            msg = (
                                f"ETA {tr_eval.eta_days * 24:.1f} h ({tr_eval.eta_days:.2f} d) exceeds "
                                f"time-to-stockout {rec_t50 * 24:.1f} h minus {params.eta_safety_margin_days * 24:.1f} h margin"
                            )
                            checks.append(
                                ConstraintCheck(
                                    name="ETA_SAFETY",
                                    passed=False,
                                    measured=f"{tr_eval.eta_days:.2f} d ({tr_eval.eta_days * 24:.1f} h)",
                                    threshold=f"<= {max(0.0, eta_limit):.2f} d",
                                    detail=msg,
                                )
                            )
                            if not any(r.donor_facility_id == don_fid for r in rejections):
                                rejections.append(
                                    CandidateRejection(
                                        donor_facility_id=don_fid,
                                        donor_code=don_fac.code,
                                        donor_name=don_fac.name,
                                        first_failing_constraint="ETA_SAFETY",
                                        reason=msg,
                                        constraints=checks,
                                    )
                                )
                            continue
                    checks.append(
                        ConstraintCheck(
                            name="ETA_SAFETY",
                            passed=True,
                            measured=f"{tr_eval.eta_days:.2f} d ({tr_eval.eta_days * 24:.1f} h)",
                            threshold=(
                                f"<= {rec_t50 - params.eta_safety_margin_days:.2f} d"
                                if rec_t50 is not None
                                else "Within horizon"
                            ),
                            detail="Arrives safely before predicted stockout minus safety margin.",
                        )
                    )

                    # Cap qty by vehicle capacity
                    cap_qty = min(desired_qty, tr_eval.max_qty_by_vehicle)
                    cap_qty = _round_down_multiple(cap_qty, med.transfer_multiple)
                    if cap_qty < med.transfer_multiple:
                        continue

                    # Constraint 3: Batch selection & Shelf-life
                    arrival_day = max(1, int(math.ceil(tr_eval.eta_days)))
                    arrival_date = as_of_date + timedelta(days=arrival_day)
                    rec_mu = max(0.05, rec_fc.mean_demand)

                    sr_record = surpluses[don_pair]
                    selected_batches: List[ProposalBatchAllocation] = []
                    qty_to_allocate = cap_qty
                    shelf_life_failure_reason: Optional[str] = None
                    min_days_seen: Optional[int] = None

                    # Re-sort donor batches by wastage risk descending, then earliest expiry
                    ordered_lots = sorted(
                        sr_record.donor_batches,
                        key=lambda l: (-round(l.wastage_qty, 4), l.expiry_date, l.batch_id),
                    )
                    for lot in ordered_lots:
                        if qty_to_allocate < med.transfer_multiple:
                            break
                        rem_lot = batch_remaining_avail.get(lot.batch_id, 0)
                        if rem_lot < med.transfer_multiple:
                            continue
                        days_remaining = (lot.expiry_date - arrival_date).days
                        min_days_seen = days_remaining if min_days_seen is None else min(min_days_seen, days_remaining)
                        if days_remaining < med.min_remaining_shelf_life_days:
                            shelf_life_failure_reason = (
                                f"Batch {lot.batch_no} has {days_remaining} d remaining at arrival "
                                f"(< min {med.min_remaining_shelf_life_days} d)"
                            )
                            continue
                        max_consumable = int(
                            math.floor(rec_mu * max(0, days_remaining - params.min_receiver_shelf_life_buffer_days))
                        )
                        max_lot_take = min(rem_lot, qty_to_allocate, max_consumable)
                        lot_take = _round_down_multiple(max_lot_take, med.transfer_multiple)
                        if lot_take < med.transfer_multiple:
                            shelf_life_failure_reason = (
                                f"Batch {lot.batch_no} shelf-life cap ({max_consumable} units) below "
                                f"transfer multiple {med.transfer_multiple}"
                            )
                            continue
                        # Check consumption time + buffer <= days_remaining
                        cons_days = lot_take / rec_mu
                        if cons_days + params.min_receiver_shelf_life_buffer_days > days_remaining + 1e-6:
                            continue

                        wastage_avoided_here = min(lot.wastage_qty, float(lot_take))
                        selected_batches.append(
                            ProposalBatchAllocation(
                                batch_id=lot.batch_id,
                                batch_no=lot.batch_no,
                                qty=lot_take,
                                expiry_date=lot.expiry_date,
                                wastage_avoided_qty=wastage_avoided_here,
                            )
                        )
                        qty_to_allocate -= lot_take

                    actual_qty = sum(b.qty for b in selected_batches)
                    if actual_qty < med.transfer_multiple:
                        reason = shelf_life_failure_reason or "No donor batch satisfies receiver minimum shelf-life"
                        checks.append(
                            ConstraintCheck(
                                name="SHELF_LIFE",
                                passed=False,
                                measured=f"{min_days_seen if min_days_seen is not None else 0} d",
                                threshold=f">= {med.min_remaining_shelf_life_days} d",
                                detail=reason,
                            )
                        )
                        if not any(r.donor_facility_id == don_fid for r in rejections):
                            rejections.append(
                                CandidateRejection(
                                    donor_facility_id=don_fid,
                                    donor_code=don_fac.code,
                                    donor_name=don_fac.name,
                                    first_failing_constraint="SHELF_LIFE",
                                    reason=reason,
                                    constraints=checks,
                                )
                            )
                        continue

                    min_selected_days = min((b.expiry_date - arrival_date).days for b in selected_batches)
                    checks.append(
                        ConstraintCheck(
                            name="SHELF_LIFE",
                            passed=True,
                            measured=f"{min_selected_days} d at arrival",
                            threshold=f">= {med.min_remaining_shelf_life_days} d + 7d buffer",
                            detail="Selected batches can be fully consumed before expiry.",
                        )
                    )

                    # Re-evaluate transport cost on actual_qty
                    tr_final = evaluate_transport(don_fac, rec_fac, med, actual_qty, vehicles, params)
                    if not tr_final.feasible or tr_final.vehicle is None:
                        continue

                    # Constraint 4: Quantity multiple
                    checks.append(
                        ConstraintCheck(
                            name="QUANTITY_MULTIPLE",
                            passed=True,
                            measured=f"{actual_qty} units",
                            threshold=f"Multiple of {med.transfer_multiple}",
                            detail=f"Within remaining need ({remaining_need}) and donor surplus ({don_surplus}).",
                        )
                    )

                    # Constraint 5: Donor safety verification (re-run donor projection)
                    sim_donor_outgoing = dict(committed_outgoing_by_batch)
                    for bid, q in extra_outgoing_by_batch.items():
                        sim_donor_outgoing[bid] = sim_donor_outgoing.get(bid, 0) + q
                    for sb in selected_batches:
                        sim_donor_outgoing[sb.batch_id] = sim_donor_outgoing.get(sb.batch_id, 0) + sb.qty

                    don_after_proj = project_pair(
                        facility_id=don_fid,
                        medicine_id=med_id,
                        as_of_date=as_of_date,
                        horizon_days=params.horizon_days,
                        batches=batches_by_pair.get(don_pair, []),
                        committed_outgoing_by_batch=sim_donor_outgoing,
                        mu_daily=don_fc.mu_daily,
                        sigma=don_fc.sigma,
                        lead_time_eff_days=don_risk.lead_time_eff_days,
                        open_pos=open_pos_by_pair.get(don_pair, []),
                        committed_transfers=committed_transfers_by_pair.get(don_pair, []),
                        typical_shelf_life_days=med.typical_shelf_life_days,
                    )
                    don_after_wastage = sum(o.wastage_qty for o in don_after_proj.p50.batch_outcomes.values())
                    don_after_risk = assess_risk(
                        don_fid,
                        med,
                        don_fc,
                        don_after_proj,
                        don_after_wastage,
                        horizon_days=params.horizon_days,
                    )

                    donor_safe = (
                        RISK_RANK[don_after_risk.risk_class] < RISK_RANK["MEDIUM"]
                        and don_after_proj.stockout_prob_in_lead <= 0.10
                    )
                    if not donor_safe:
                        msg = (
                            f"Donor {don_fac.code} post-transfer risk would become {don_after_risk.risk_class} "
                            f"(P={don_after_proj.stockout_prob_in_lead:.2f} > 0.10)"
                        )
                        checks.append(
                            ConstraintCheck(
                                name="DONOR_SAFETY",
                                passed=False,
                                measured=f"{don_after_risk.risk_class} (P={don_after_proj.stockout_prob_in_lead:.2f})",
                                threshold="LOW and P <= 0.10",
                                detail=msg,
                            )
                        )
                        if not any(r.donor_facility_id == don_fid for r in rejections):
                            rejections.append(
                                CandidateRejection(
                                    donor_facility_id=don_fid,
                                    donor_code=don_fac.code,
                                    donor_name=don_fac.name,
                                    first_failing_constraint="DONOR_SAFETY",
                                    reason=msg,
                                    constraints=checks,
                                )
                            )
                        continue

                    checks.append(
                        ConstraintCheck(
                            name="DONOR_SAFETY",
                            passed=True,
                            measured=f"{don_after_risk.risk_class} (P={don_after_proj.stockout_prob_in_lead:.2f})",
                            threshold="LOW and P <= 0.10",
                            detail="Re-simulation confirms donor remains safe through lead time.",
                        )
                    )

                    # Constraint 6: Receiver verification (re-run receiver projection)
                    candidate_arrivals = list(extra_arrivals_by_pair.get(rec_pair, []))
                    for sb in selected_batches:
                        candidate_arrivals.append(
                            ScheduledArrival(
                                day=arrival_day,
                                qty=float(sb.qty),
                                expiry_date=sb.expiry_date,
                                batch_id=-50000 - sb.batch_id,
                                batch_no=sb.batch_no,
                                unit_cost=med.unit_cost,
                                source="proposal",
                            )
                        )
                    rec_after_proj = project_pair(
                        facility_id=rec_fid,
                        medicine_id=med_id,
                        as_of_date=as_of_date,
                        horizon_days=params.horizon_days,
                        batches=batches_by_pair.get(rec_pair, []),
                        committed_outgoing_by_batch=committed_outgoing_by_batch,
                        mu_daily=rec_fc.mu_daily,
                        sigma=rec_fc.sigma,
                        lead_time_eff_days=rec_risk_base.lead_time_eff_days,
                        open_pos=open_pos_by_pair.get(rec_pair, []),
                        committed_transfers=committed_transfers_by_pair.get(rec_pair, []),
                        typical_shelf_life_days=med.typical_shelf_life_days,
                        extra_arrivals=candidate_arrivals,
                    )
                    rec_after_risk = assess_risk(
                        rec_fid,
                        med,
                        rec_fc,
                        rec_after_proj,
                        sum(o.wastage_qty for o in rec_after_proj.p50.batch_outcomes.values()),
                        horizon_days=params.horizon_days,
                    )

                    before_t = current_rec_proj.p50.stockout_time_days
                    after_t = rec_after_proj.p50.stockout_time_days
                    improved_t = (before_t is not None and (after_t is None or after_t > before_t + 0.05))
                    improved_p = (
                        rec_after_proj.stockout_prob_in_lead < current_rec_proj.stockout_prob_in_lead - 1e-4
                        or (current_rec_proj.stockout_prob_in_lead <= 1e-4 and improved_t)
                    )
                    if not (improved_t and improved_p):
                        msg = "Receiver re-simulation did not reduce stockout risk sufficiently"
                        checks.append(
                            ConstraintCheck(
                                name="RECEIVER_VERIFICATION",
                                passed=False,
                                measured=(
                                    f"T: {before_t if before_t is not None else '>60'} -> "
                                    f"{after_t if after_t is not None else '>60'}"
                                ),
                                threshold="Strictly later stockout & lower P",
                                detail=msg,
                            )
                        )
                        continue

                    checks.append(
                        ConstraintCheck(
                            name="RECEIVER_VERIFICATION",
                            passed=True,
                            measured=(
                                f"T: {before_t:.1f}d -> {f'{after_t:.1f}d' if after_t is not None else '>60d'}, "
                                f"P: {current_rec_proj.stockout_prob_in_lead:.2f} -> {rec_after_proj.stockout_prob_in_lead:.2f}"
                            ),
                            threshold="Risk reduced",
                            detail="Re-simulation verifies extended runway and lower stockout probability.",
                        )
                    )

                    # Compute exact wastage avoided on donor batches
                    don_before_wastage = sum(
                        projections[don_pair].p50.batch_outcomes[sb.batch_id].wastage_qty
                        for sb in selected_batches
                        if sb.batch_id in projections[don_pair].p50.batch_outcomes
                    )
                    don_after_selected_wastage = sum(
                        don_after_proj.p50.batch_outcomes[sb.batch_id].wastage_qty
                        for sb in selected_batches
                        if sb.batch_id in don_after_proj.p50.batch_outcomes
                    )
                    wastage_avoided_units = max(0.0, don_before_wastage - don_after_selected_wastage)
                    wastage_avoided_value = wastage_avoided_units * med.unit_cost

                    # Edge Score
                    s_urg = clamp(1.0 - (before_t / current_rec_risk.lead_time_eff_days), 0.0, 1.0) if before_t is not None else 0.0
                    s_exp = min(1.0, wastage_avoided_units / max(1, actual_qty))
                    transfer_val = max(1e-6, actual_qty * med.unit_cost)
                    s_cost = 1.0 - min(1.0, tr_final.transport_cost / (0.2 * transfer_val))
                    s_time = 1.0 - min(1.0, tr_final.transit_hours / 24.0)

                    edge_score = round(
                        params.weight_urgency * s_urg
                        + params.weight_expiry * s_exp
                        + params.weight_cost * s_cost
                        + params.weight_speed * s_time,
                        4,
                    )

                    prop = RedistributionProposal(
                        proposal_key=_make_proposal_key(
                            don_fid, rec_fid, med_id, selected_batches, actual_qty, data_version
                        ),
                        medicine_id=med_id,
                        donor_facility_id=don_fid,
                        receiver_facility_id=rec_fid,
                        qty=actual_qty,
                        batches=selected_batches,
                        vehicle_id=tr_final.vehicle.id,
                        vehicle_name=tr_final.vehicle.name,
                        distance_km=round(tr_final.distance_km, 2),
                        transit_hours=round(tr_final.transit_hours, 2),
                        eta_days=round(tr_final.eta_days, 3),
                        trips=tr_final.trips,
                        transport_cost=round(tr_final.transport_cost, 2),
                        edge_score=edge_score,
                        constraints=checks,
                        receiver_before_p50=before_t,
                        receiver_after_p50=after_t,
                        receiver_before_prob=round(current_rec_proj.stockout_prob_in_lead, 4),
                        receiver_after_prob=round(rec_after_proj.stockout_prob_in_lead, 4),
                        receiver_before_risk=current_rec_risk.risk_class,
                        receiver_after_risk=rec_after_risk.risk_class,
                        donor_before_risk=don_risk.risk_class,
                        donor_after_risk=don_after_risk.risk_class,
                        donor_after_prob=round(don_after_proj.stockout_prob_in_lead, 4),
                        wastage_avoided_units=round(wastage_avoided_units, 2),
                        wastage_avoided_value=round(wastage_avoided_value, 2),
                        is_expiry_driven=is_expiry_opp,
                    )

                    rank_tuple = (edge_score, -don_fid)
                    if best_candidate is None or rank_tuple > best_candidate[0]:
                        best_candidate = (rank_tuple, prop, arrival_day)

                if best_candidate is None:
                    break

                _, chosen_prop, arr_day = best_candidate
                proposals.append(chosen_prop)
                don_pair_chosen = (chosen_prop.donor_facility_id, med_id)
                donor_remaining_surplus[don_pair_chosen] = max(
                    0, donor_remaining_surplus[don_pair_chosen] - chosen_prop.qty
                )
                for sb in chosen_prop.batches:
                    batch_remaining_avail[sb.batch_id] = max(0, batch_remaining_avail[sb.batch_id] - sb.qty)
                    extra_outgoing_by_batch[sb.batch_id] = extra_outgoing_by_batch.get(sb.batch_id, 0) + sb.qty
                    extra_arrivals_by_pair.setdefault(rec_pair, []).append(
                        ScheduledArrival(
                            day=arr_day,
                            qty=float(sb.qty),
                            expiry_date=sb.expiry_date,
                            batch_id=-50000 - sb.batch_id,
                            batch_no=sb.batch_no,
                            unit_cost=med.unit_cost,
                            source="proposal",
                        )
                    )
                remaining_need = max(0, remaining_need - chosen_prop.qty)

            # Check if shortage remains unmatched (only report true shortages, not expiry-only opps)
            if remaining_need >= med.transfer_multiple and not is_expiry_opp:
                rec_proj_now = project_pair(
                    facility_id=rec_fid,
                    medicine_id=med_id,
                    as_of_date=as_of_date,
                    horizon_days=params.horizon_days,
                    batches=batches_by_pair.get(rec_pair, []),
                    committed_outgoing_by_batch=committed_outgoing_by_batch,
                    mu_daily=rec_fc.mu_daily,
                    sigma=rec_fc.sigma,
                    lead_time_eff_days=rec_risk_base.lead_time_eff_days,
                    open_pos=open_pos_by_pair.get(rec_pair, []),
                    committed_transfers=committed_transfers_by_pair.get(rec_pair, []),
                    typical_shelf_life_days=med.typical_shelf_life_days,
                    extra_arrivals=extra_arrivals_by_pair.get(rec_pair, []),
                )
                t_now = rec_proj_now.p50.stockout_time_days
                if t_now is not None and t_now < rec_risk_base.lead_time_eff_days:
                    unmatched.append(
                        UnmatchedShortage(
                            facility_id=rec_fid,
                            medicine_id=med_id,
                            remaining_need_qty=remaining_need,
                            p50_stockout_days=t_now,
                            lead_time_eff_days=rec_risk_base.lead_time_eff_days,
                            risk_class=rec_risk_base.risk_class,
                            candidate_rejections=rejections,
                        )
                    )

    return RedistributionOutput(
        proposals=proposals,
        unmatched_shortages=unmatched,
        donor_extra_outgoing_by_batch=extra_outgoing_by_batch,
        receiver_extra_arrivals=extra_arrivals_by_pair,
    )
