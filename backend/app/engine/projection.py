from dataclasses import dataclass, field
from datetime import date, timedelta
import math
from typing import Dict, List, Optional

from app.engine.domain import BatchRecord, CommittedTransferArrival, OpenPORecord


def normal_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


@dataclass
class ScheduledArrival:
    day: int  # 1..H
    qty: float
    expiry_date: date
    batch_id: int
    batch_no: str
    unit_cost: float
    source: str  # po | transfer | proposal


@dataclass
class BatchSimulationOutcome:
    batch_id: int
    batch_no: str
    expiry_date: date
    initial_qty: float
    unit_cost: float
    days_to_expiry: int
    consumed_before_expiry: float
    wastage_qty: float
    wastage_value: float
    remaining_at_horizon: float


@dataclass
class DailyProjectionPoint:
    day: int
    date: date
    opening_stock: float
    arrivals_qty: float
    expired_qty: float
    demand_qty: float
    dispensed_qty: float
    unmet_qty: float
    closing_stock: float


@dataclass
class SingleRunProjection:
    daily: List[DailyProjectionPoint]
    stockout_time_days: Optional[float]  # None means no stockout within H
    batch_outcomes: Dict[int, BatchSimulationOutcome]
    total_expired_qty: float
    total_unmet_qty: float


@dataclass
class PairProjection:
    facility_id: int
    medicine_id: int
    on_hand_total: int
    usable_stock_now: int
    expired_quarantine_qty: int
    committed_outgoing_qty: int
    committed_inbound_qty: int
    open_po_qty: int
    p10: SingleRunProjection
    p50: SingleRunProjection
    p90: SingleRunProjection
    days_of_cover: Optional[float]
    stockout_prob_in_lead: float
    lead_time_eff_days: float


def build_arrivals_for_pair(
    as_of_date: date,
    horizon_days: int,
    open_pos: List[OpenPORecord],
    committed_transfers: List[CommittedTransferArrival],
    typical_shelf_life_days: int,
    extra_arrivals: Optional[List[ScheduledArrival]] = None,
) -> List[ScheduledArrival]:
    arrivals: List[ScheduledArrival] = []
    for po in open_pos:
        day_offset = (po.expected_date - as_of_date).days
        arrival_day = max(1, day_offset)
        if arrival_day <= horizon_days and po.qty > 0:
            arrivals.append(
                ScheduledArrival(
                    day=arrival_day,
                    qty=float(po.qty),
                    expiry_date=po.expected_date + timedelta(days=typical_shelf_life_days),
                    batch_id=-10000 - po.po_id,
                    batch_no=f"PO-{po.po_id}",
                    unit_cost=po.unit_price,
                    source="po",
                )
            )
    for tr in committed_transfers:
        arrival_day = max(1, int(math.ceil(tr.eta_days)))
        if arrival_day <= horizon_days and tr.qty > 0:
            arrivals.append(
                ScheduledArrival(
                    day=arrival_day,
                    qty=float(tr.qty),
                    expiry_date=tr.expiry_date,
                    batch_id=tr.batch_id,
                    batch_no=f"TR-{tr.transfer_id}-{tr.batch_id}",
                    unit_cost=0.0,
                    source="transfer",
                )
            )
    if extra_arrivals:
        for ea in extra_arrivals:
            if 1 <= ea.day <= horizon_days and ea.qty > 0:
                arrivals.append(ea)
    return arrivals


def _simulate_fefo_single(
    as_of_date: date,
    horizon_days: int,
    initial_batches: List[BatchRecord],
    committed_outgoing_by_batch: Dict[int, int],
    daily_demand: List[float],
    arrivals: List[ScheduledArrival],
) -> SingleRunProjection:
    # Active working lots: list of mutable dicts
    lots: List[dict] = []
    for b in initial_batches:
        if b.status != "active":
            continue
        if b.expiry_date < as_of_date + timedelta(days=1):
            continue
        avail = max(0, b.qty_on_hand - committed_outgoing_by_batch.get(b.id, 0))
        if avail <= 0:
            continue
        lots.append(
            {
                "batch_id": b.id,
                "batch_no": b.batch_no,
                "expiry_date": b.expiry_date,
                "initial_qty": float(avail),
                "remaining": float(avail),
                "consumed": 0.0,
                "wasted": 0.0,
                "unit_cost": b.unit_cost,
                "is_initial": True,
            }
        )

    arrivals_by_day: Dict[int, List[ScheduledArrival]] = {}
    for arr in arrivals:
        arrivals_by_day.setdefault(arr.day, []).append(arr)

    # Extend lot expiry tracking up to 90 days when active batches expire in (horizon_days, 90]
    max_exp_90 = horizon_days
    for lot in lots:
        dte = (lot["expiry_date"] - as_of_date).days
        if horizon_days < dte <= 90:
            max_exp_90 = max(max_exp_90, dte + 1)
    tail_demand = sum(daily_demand[-7:]) / min(7, len(daily_demand)) if daily_demand else 0.0

    daily_points: List[DailyProjectionPoint] = []
    stockout_time_days: Optional[float] = None
    total_expired = 0.0
    total_unmet = 0.0

    for day in range(1, max_exp_90 + 1):
        sim_date = as_of_date + timedelta(days=day)

        arrived_today = 0.0
        for arr in arrivals_by_day.get(day, []):
            if arr.expiry_date >= sim_date:
                lots.append(
                    {
                        "batch_id": arr.batch_id,
                        "batch_no": arr.batch_no,
                        "expiry_date": arr.expiry_date,
                        "initial_qty": float(arr.qty),
                        "remaining": float(arr.qty),
                        "consumed": 0.0,
                        "wasted": 0.0,
                        "unit_cost": arr.unit_cost,
                        "is_initial": False,
                    }
                )
                arrived_today += float(arr.qty)

        # Remove batches expired before sim_date (usable on dates <= expiry_date)
        expired_today = 0.0
        for lot in lots:
            if lot["remaining"] > 0.0 and lot["expiry_date"] < sim_date:
                w = lot["remaining"]
                lot["wasted"] += w
                lot["remaining"] = 0.0
                expired_today += w
        if day <= horizon_days:
            total_expired += expired_today

        opening_stock = sum(lot["remaining"] for lot in lots)
        demand = max(0.0, daily_demand[day - 1]) if day - 1 < len(daily_demand) else max(0.0, tail_demand)

        # FEFO sort: earliest expiry first, deterministic tie-breaker on batch_id
        lots.sort(key=lambda x: (x["expiry_date"], x["batch_id"]))

        remaining_demand = demand
        dispensed_today = 0.0
        for lot in lots:
            if remaining_demand <= 1e-9:
                break
            if lot["remaining"] <= 1e-9:
                continue
            take = min(lot["remaining"], remaining_demand)
            lot["remaining"] -= take
            lot["consumed"] += take
            remaining_demand -= take
            dispensed_today += take

        unmet_today = max(0.0, remaining_demand)
        if day <= horizon_days:
            if unmet_today > 1e-6 and stockout_time_days is None:
                if demand > 1e-9:
                    stockout_time_days = (day - 1) + (opening_stock / demand)
                else:
                    stockout_time_days = float(day - 1)
            total_unmet += unmet_today

            closing_stock = sum(lot["remaining"] for lot in lots)
            daily_points.append(
                DailyProjectionPoint(
                    day=day,
                    date=sim_date,
                    opening_stock=opening_stock,
                    arrivals_qty=arrived_today,
                    expired_qty=expired_today,
                    demand_qty=demand,
                    dispensed_qty=dispensed_today,
                    unmet_qty=unmet_today,
                    closing_stock=closing_stock,
                )
            )

    outcomes: Dict[int, BatchSimulationOutcome] = {}
    for lot in lots:
        if not lot["is_initial"]:
            continue
        bid = int(lot["batch_id"])
        outcomes[bid] = BatchSimulationOutcome(
            batch_id=bid,
            batch_no=lot["batch_no"],
            expiry_date=lot["expiry_date"],
            initial_qty=lot["initial_qty"],
            unit_cost=lot["unit_cost"],
            days_to_expiry=(lot["expiry_date"] - as_of_date).days,
            consumed_before_expiry=lot["consumed"],
            wastage_qty=lot["wasted"],
            wastage_value=lot["wasted"] * lot["unit_cost"],
            remaining_at_horizon=lot["remaining"],
        )

    return SingleRunProjection(
        daily=daily_points,
        stockout_time_days=stockout_time_days,
        batch_outcomes=outcomes,
        total_expired_qty=total_expired,
        total_unmet_qty=total_unmet,
    )


def project_pair(
    facility_id: int,
    medicine_id: int,
    as_of_date: date,
    horizon_days: int,
    batches: List[BatchRecord],
    committed_outgoing_by_batch: Dict[int, int],
    mu_daily: List[float],
    sigma: float,
    lead_time_eff_days: float,
    open_pos: List[OpenPORecord],
    committed_transfers: List[CommittedTransferArrival],
    typical_shelf_life_days: int,
    extra_arrivals: Optional[List[ScheduledArrival]] = None,
) -> PairProjection:
    on_hand_total = sum(b.qty_on_hand for b in batches if b.status == "active")
    expired_quarantine_qty = sum(
        b.qty_on_hand
        for b in batches
        if (b.status == "quarantined" or (b.status == "active" and b.expiry_date < as_of_date + timedelta(days=1)))
    )
    usable_now_gross = sum(
        b.qty_on_hand
        for b in batches
        if b.status == "active" and b.expiry_date >= as_of_date + timedelta(days=1)
    )
    committed_outgoing_qty = sum(
        min(b.qty_on_hand, committed_outgoing_by_batch.get(b.id, 0))
        for b in batches
        if b.status == "active" and b.expiry_date >= as_of_date + timedelta(days=1)
    )
    usable_stock_now = max(0, usable_now_gross - committed_outgoing_qty)

    arrivals = build_arrivals_for_pair(
        as_of_date=as_of_date,
        horizon_days=horizon_days,
        open_pos=open_pos,
        committed_transfers=committed_transfers,
        typical_shelf_life_days=typical_shelf_life_days,
        extra_arrivals=extra_arrivals,
    )

    p50_demand = [max(0.0, float(mu_daily[t - 1])) for t in range(1, horizon_days + 1)]
    p90_demand = [
        max(0.0, float(mu_daily[t - 1]) + 1.28 * sigma * (math.sqrt(t) - math.sqrt(t - 1)))
        for t in range(1, horizon_days + 1)
    ]
    p10_demand = [
        max(0.0, float(mu_daily[t - 1]) - 1.28 * sigma * (math.sqrt(t) - math.sqrt(t - 1)))
        for t in range(1, horizon_days + 1)
    ]

    p50 = _simulate_fefo_single(as_of_date, horizon_days, batches, committed_outgoing_by_batch, p50_demand, arrivals)
    p90 = _simulate_fefo_single(as_of_date, horizon_days, batches, committed_outgoing_by_batch, p90_demand, arrivals)
    p10 = _simulate_fefo_single(as_of_date, horizon_days, batches, committed_outgoing_by_batch, p10_demand, arrivals)

    # Stockout probability within lead-time window L_eff
    l_eff = max(1.0, float(lead_time_eff_days))
    l_int = min(horizon_days, int(math.floor(l_eff)))
    l_frac = max(0.0, min(1.0, l_eff - l_int))

    arrivals_in_l = sum(arr.qty for arr in arrivals if arr.day <= l_eff)
    expired_in_l = sum(pt.expired_qty for pt in p50.daily[: min(horizon_days, int(math.ceil(l_eff)))])
    s_l = usable_stock_now + arrivals_in_l - expired_in_l

    d_l = sum(p50_demand[:l_int])
    if l_int < len(p50_demand) and l_frac > 0.0:
        d_l += l_frac * p50_demand[l_int]

    denom = sigma * math.sqrt(l_eff)
    if denom <= 1e-9:
        prob = 1.0 if s_l < d_l else 0.0
    else:
        z = (s_l - d_l) / denom
        prob = max(0.0, min(1.0, 1.0 - normal_cdf(z)))

    return PairProjection(
        facility_id=facility_id,
        medicine_id=medicine_id,
        on_hand_total=on_hand_total,
        usable_stock_now=usable_stock_now,
        expired_quarantine_qty=expired_quarantine_qty,
        committed_outgoing_qty=committed_outgoing_qty,
        committed_inbound_qty=sum(tr.qty for tr in committed_transfers),
        open_po_qty=sum(po.qty for po in open_pos),
        p10=p10,
        p50=p50,
        p90=p90,
        days_of_cover=p50.stockout_time_days,
        stockout_prob_in_lead=prob,
        lead_time_eff_days=l_eff,
    )
