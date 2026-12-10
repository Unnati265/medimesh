from dataclasses import dataclass
from datetime import date, timedelta
import math
from typing import Dict, List

from app.engine.domain import BatchRecord, EngineParams, MedicineInfo
from app.engine.expiry import BatchExpiryItem
from app.engine.forecast import ForecastResult
from app.engine.projection import PairProjection
from app.engine.risk import RISK_RANK, RiskAssessment


@dataclass
class SurplusBatchLot:
    batch_id: int
    batch_no: str
    expiry_date: date
    available_qty: int
    wastage_qty: float
    unit_cost: float


@dataclass
class SurplusRecord:
    facility_id: int
    medicine_id: int
    usable_stock_now: int
    retention_target: float
    safety_stock: float
    transferable_surplus_qty: int
    transferable_value: float
    donor_batches: List[SurplusBatchLot]


def identify_surplus(
    facility_id: int,
    medicine: MedicineInfo,
    as_of_date: date,
    params: EngineParams,
    forecast: ForecastResult,
    projection: PairProjection,
    risk: RiskAssessment,
    batches: List[BatchRecord],
    committed_outgoing_by_batch: Dict[int, int],
    expiry_items: List[BatchExpiryItem],
) -> SurplusRecord:
    l_eff = projection.lead_time_eff_days
    z = params.z_for_ved(medicine.ved_class)
    safety_stock = z * forecast.sigma * math.sqrt(max(1.0, l_eff))

    cover_days = int(math.ceil(l_eff + params.review_period_days))
    demand_window = sum(forecast.mu_daily[:cover_days])
    retention_target = demand_window + safety_stock

    if RISK_RANK[risk.risk_class] >= RISK_RANK["MEDIUM"]:
        return SurplusRecord(
            facility_id=facility_id,
            medicine_id=medicine.id,
            usable_stock_now=projection.usable_stock_now,
            retention_target=retention_target,
            safety_stock=safety_stock,
            transferable_surplus_qty=0,
            transferable_value=0.0,
            donor_batches=[],
        )

    raw_surplus = max(0.0, projection.usable_stock_now - retention_target)
    mult = max(1, medicine.transfer_multiple)
    floored_surplus = (int(math.floor(raw_surplus)) // mult) * mult

    exp_wastage_map = {e.batch_id: e.wastage_qty_p50 for e in expiry_items}
    eligible_batches: List[SurplusBatchLot] = []
    for b in batches:
        if b.status != "active" or b.expiry_date < as_of_date + timedelta(days=1):
            continue
        avail = max(0, b.qty_on_hand - committed_outgoing_by_batch.get(b.id, 0))
        if avail <= 0:
            continue
        eligible_batches.append(
            SurplusBatchLot(
                batch_id=b.id,
                batch_no=b.batch_no,
                expiry_date=b.expiry_date,
                available_qty=avail,
                wastage_qty=exp_wastage_map.get(b.id, 0.0),
                unit_cost=b.unit_cost,
            )
        )

    # Order donor batches by wastage risk descending, then earliest expiry
    eligible_batches.sort(key=lambda lot: (-round(lot.wastage_qty, 4), lot.expiry_date, lot.batch_id))

    if floored_surplus <= 0:
        eligible_batches = []

    return SurplusRecord(
        facility_id=facility_id,
        medicine_id=medicine.id,
        usable_stock_now=projection.usable_stock_now,
        retention_target=retention_target,
        safety_stock=safety_stock,
        transferable_surplus_qty=floored_surplus,
        transferable_value=floored_surplus * medicine.unit_cost,
        donor_batches=eligible_batches,
    )
