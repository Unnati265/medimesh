from dataclasses import dataclass, field
from datetime import date, timedelta
import hashlib
import math
from typing import Dict, List, Optional, Tuple

from app.engine.domain import (
    EngineParams,
    FacilityInfo,
    MedicineInfo,
    SupplierInfo,
    SupplierMedicineInfo,
)
from app.engine.expiry import BatchExpiryItem
from app.engine.forecast import ForecastResult
from app.engine.projection import PairProjection


@dataclass
class ProcurementRecommendation:
    recommendation_key: str
    facility_id: int
    medicine_id: int
    supplier_id: int
    supplier_name: str
    recommended_qty: int
    unit_price: float
    total_cost: float
    is_emergency: bool
    effective_lead_days: float
    order_by_date: date
    urgency: str  # ORDER_NOW | SCHEDULED | EMERGENCY_BRIDGE
    gap_days: float
    rop: float
    order_up_to: float
    inventory_position: float
    baseline_qty: int
    baseline_cost: float
    baseline_urgency: str
    baseline_gap_days: float
    qty_avoided_by_redistribution: int
    cost_avoided_by_redistribution: float
    reason_codes: List[str] = field(default_factory=list)


def _round_up_pack(val: float, pack: int, moq: int) -> int:
    if val <= 0:
        return 0
    p = max(1, pack)
    q = int(math.ceil(val / p) * p)
    if q < moq:
        q = int(math.ceil(moq / p) * p)
    return q


def _make_rec_key(
    facility_id: int,
    medicine_id: int,
    supplier_id: int,
    qty: int,
    is_emergency: bool,
    data_version: int,
) -> str:
    raw = f"PO|{facility_id}|{medicine_id}|{supplier_id}|{qty}|{int(is_emergency)}|{data_version}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _compute_single_procurement(
    *,
    as_of_date: date,
    data_version: int,
    params: EngineParams,
    facility: FacilityInfo,
    medicine: MedicineInfo,
    forecast: ForecastResult,
    projection: PairProjection,
    proposed_inbound_qty: int,
    expiry_items: List[BatchExpiryItem],
    suppliers: Dict[int, SupplierInfo],
    supplier_options: List[SupplierMedicineInfo],
    supplier_delay_days_map: Dict[Tuple[Optional[int], Optional[int]], int],
    force_for_baseline_diff: bool = False,
) -> Optional[ProcurementRecommendation]:
    if not supplier_options or forecast.mean_demand <= 1e-6:
        return None

    # Stop ordering if facility already has wastage risk for this medicine
    has_wastage = any(e.wastage_qty_p50 > 1e-6 for e in expiry_items)
    if has_wastage:
        return None

    # Build candidate supplier choices (standard + emergency if capable)
    candidates = []
    for sm in supplier_options:
        sup = suppliers[sm.supplier_id]
        extra_delay = (
            supplier_delay_days_map.get((sup.id, medicine.id), 0)
            + supplier_delay_days_map.get((sup.id, None), 0)
            + supplier_delay_days_map.get((None, medicine.id), 0)
            + supplier_delay_days_map.get((None, None), 0)
        )
        std_l_eff = sm.lead_time_days + (1.0 - sm.reliability) * 3.0 + extra_delay
        candidates.append((sm, sup, False, std_l_eff, sm.unit_price))
        if sup.is_emergency_capable:
            em_l_eff = sup.emergency_lead_days + (1.0 - sm.reliability) * 1.5 + extra_delay
            em_price = sm.unit_price * (1.0 + sup.emergency_price_premium_pct / 100.0)
            candidates.append((sm, sup, True, em_l_eff, em_price))

    t50 = projection.p50.stockout_time_days
    t50_cmp = t50 if t50 is not None else float(params.horizon_days + 100)

    # Pick cheapest supplier with l_eff <= T, else fastest supplier
    feasible = [c for c in candidates if c[3] <= t50_cmp]
    if feasible:
        chosen_sm, chosen_sup, is_em, l_eff_sup, unit_price = min(feasible, key=lambda c: (c[4], c[3], c[1].id))
    else:
        chosen_sm, chosen_sup, is_em, l_eff_sup, unit_price = min(candidates, key=lambda c: (c[3], c[4], c[1].id))

    mu = forecast.mean_demand
    z = params.z_for_ved(medicine.ved_class)
    ss = z * forecast.sigma * math.sqrt(max(1.0, l_eff_sup))
    rop = mu * l_eff_sup + ss
    order_up_to = mu * (l_eff_sup + params.review_period_days + params.procurement_cycle_days) + ss

    ip = float(projection.usable_stock_now + projection.open_po_qty + projection.committed_inbound_qty + proposed_inbound_qty)

    # Projected stock at day ceil(l_eff_sup)
    l_idx = min(params.horizon_days - 1, max(0, int(math.ceil(l_eff_sup)) - 1))
    projected_at_l = projection.p50.daily[l_idx].closing_stock if projection.p50.daily else ip

    triggered = (projected_at_l < ss or ip <= rop)
    if not triggered and not force_for_baseline_diff:
        return None

    raw_q = max(0.0, order_up_to - ip)
    if raw_q <= 0.0:
        return None

    qty = _round_up_pack(raw_q, chosen_sm.pack_multiple, chosen_sm.moq_units)

    # Cap by facility storage capacity and consumable before expiry
    avail_storage = max(0, facility.storage_capacity_units - projection.on_hand_total)
    max_consumable = int(math.floor(mu * max(1, medicine.typical_shelf_life_days - 14)))
    cap = min(avail_storage, max_consumable) if avail_storage > 0 else max_consumable
    if cap > 0 and qty > cap:
        qty = max(0, (cap // max(1, chosen_sm.pack_multiple)) * chosen_sm.pack_multiple)
    if qty <= 0:
        return None

    if t50 is not None:
        days_until_order = t50 - l_eff_sup - 1.0
        order_by = as_of_date + timedelta(days=int(math.floor(days_until_order)))
        gap_days = max(0.0, l_eff_sup - t50)
    else:
        days_until_order = float(params.horizon_days - l_eff_sup)
        order_by = as_of_date + timedelta(days=max(1, int(math.floor(days_until_order))))
        gap_days = 0.0

    reasons = []
    if ip <= rop:
        reasons.append("IP_BELOW_ROP")
    if projected_at_l < ss:
        reasons.append("PROJECTED_BELOW_SS")
    if gap_days > 0.0:
        reasons.append("UNCOVERED_LEAD_GAP")
    if is_em:
        reasons.append("EMERGENCY_SUPPLIER_SELECTED")

    if gap_days > 0.0:
        urgency = "EMERGENCY_BRIDGE" if is_em else "ORDER_NOW"
    elif order_by <= as_of_date:
        urgency = "ORDER_NOW"
    else:
        urgency = "SCHEDULED"

    return ProcurementRecommendation(
        recommendation_key=_make_rec_key(facility.id, medicine.id, chosen_sup.id, qty, is_em, data_version),
        facility_id=facility.id,
        medicine_id=medicine.id,
        supplier_id=chosen_sup.id,
        supplier_name=chosen_sup.name,
        recommended_qty=qty,
        unit_price=round(unit_price, 2),
        total_cost=round(qty * unit_price, 2),
        is_emergency=is_em,
        effective_lead_days=round(l_eff_sup, 2),
        order_by_date=order_by,
        urgency=urgency,
        gap_days=round(gap_days, 2),
        rop=round(rop, 1),
        order_up_to=round(order_up_to, 1),
        inventory_position=round(ip, 1),
        baseline_qty=qty,
        baseline_cost=round(qty * unit_price, 2),
        baseline_urgency=urgency,
        baseline_gap_days=round(gap_days, 2),
        qty_avoided_by_redistribution=0,
        cost_avoided_by_redistribution=0.0,
        reason_codes=reasons,
    )


def compute_procurement(
    *,
    as_of_date: date,
    data_version: int,
    params: EngineParams,
    facilities: Dict[int, FacilityInfo],
    medicines: Dict[int, MedicineInfo],
    suppliers: Dict[int, SupplierInfo],
    supplier_medicines: List[SupplierMedicineInfo],
    forecasts: Dict[Tuple[int, int], ForecastResult],
    baseline_projections: Dict[Tuple[int, int], PairProjection],
    after_projections: Dict[Tuple[int, int], PairProjection],
    expiry_by_pair: Dict[Tuple[int, int], List[BatchExpiryItem]],
    proposed_inbound_by_pair: Dict[Tuple[int, int], int],
    supplier_delay_days_map: Optional[Dict[Tuple[Optional[int], Optional[int]], int]] = None,
) -> Tuple[List[ProcurementRecommendation], float]:
    sm_by_med: Dict[int, List[SupplierMedicineInfo]] = {}
    for sm in supplier_medicines:
        sm_by_med.setdefault(sm.medicine_id, []).append(sm)

    delay_map = supplier_delay_days_map or {}
    recs: List[ProcurementRecommendation] = []
    total_cost_avoided = 0.0

    for (fid, med_id) in sorted(baseline_projections.keys()):
        fac = facilities[fid]
        med = medicines[med_id]
        fc = forecasts[(fid, med_id)]
        sm_opts = sm_by_med.get(med_id, [])
        exp_items = expiry_by_pair.get((fid, med_id), [])

        base_rec = _compute_single_procurement(
            as_of_date=as_of_date,
            data_version=data_version,
            params=params,
            facility=fac,
            medicine=med,
            forecast=fc,
            projection=baseline_projections[(fid, med_id)],
            proposed_inbound_qty=0,
            expiry_items=exp_items,
            suppliers=suppliers,
            supplier_options=sm_opts,
            supplier_delay_days_map=delay_map,
        )
        after_rec = _compute_single_procurement(
            as_of_date=as_of_date,
            data_version=data_version,
            params=params,
            facility=fac,
            medicine=med,
            forecast=fc,
            projection=after_projections[(fid, med_id)],
            proposed_inbound_qty=proposed_inbound_by_pair.get((fid, med_id), 0),
            expiry_items=exp_items,
            suppliers=suppliers,
            supplier_options=sm_opts,
            supplier_delay_days_map=delay_map,
            force_for_baseline_diff=(base_rec is not None),
        )

        if after_rec is not None:
            if base_rec is not None:
                after_rec.baseline_qty = base_rec.recommended_qty
                after_rec.baseline_cost = base_rec.total_cost
                after_rec.baseline_urgency = base_rec.urgency
                after_rec.baseline_gap_days = base_rec.gap_days
                after_rec.qty_avoided_by_redistribution = max(0, base_rec.recommended_qty - after_rec.recommended_qty)
                after_rec.cost_avoided_by_redistribution = round(
                    max(0.0, base_rec.total_cost - after_rec.total_cost), 2
                )
            total_cost_avoided += after_rec.cost_avoided_by_redistribution
            recs.append(after_rec)
        elif base_rec is not None:
            # Redistribution completely eliminated the need to order!
            total_cost_avoided += base_rec.total_cost

    recs.sort(key=lambda r: (0 if r.urgency in ("ORDER_NOW", "EMERGENCY_BRIDGE") else 1, r.order_by_date, r.facility_id, r.medicine_id))
    return recs, round(total_cost_avoided, 2)
