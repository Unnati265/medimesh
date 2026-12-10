from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional

from app.engine.domain import BatchRecord, SupplierMedicineInfo
from app.engine.projection import PairProjection


@dataclass
class BatchExpiryItem:
    batch_id: int
    facility_id: int
    medicine_id: int
    batch_no: str
    expiry_date: date
    days_to_expiry: int
    qty_on_hand: int
    unit_cost: float
    consumable_before_expiry: float
    wastage_qty_p50: float
    wastage_value_p50: float
    wastage_qty_p10: float
    wastage_value_p10: float
    expiry_class: str  # EXPIRED | RED | AMBER | WATCH | GREEN
    recommended_action: str
    action_detail: str
    linked_proposal_key: Optional[str] = None


def classify_and_analyze_expiry(
    as_of_date: date,
    batches: List[BatchRecord],
    projection: PairProjection,
    supplier_options: List[SupplierMedicineInfo],
) -> List[BatchExpiryItem]:
    items: List[BatchExpiryItem] = []
    p50_map = projection.p50.batch_outcomes
    p10_map = projection.p10.batch_outcomes

    for b in batches:
        if b.qty_on_hand <= 0 or b.status == "depleted":
            continue
        days_to_exp = (b.expiry_date - as_of_date).days
        if b.status == "quarantined" or days_to_exp < 1:
            items.append(
                BatchExpiryItem(
                    batch_id=b.id,
                    facility_id=b.facility_id,
                    medicine_id=b.medicine_id,
                    batch_no=b.batch_no,
                    expiry_date=b.expiry_date,
                    days_to_expiry=days_to_exp,
                    qty_on_hand=b.qty_on_hand,
                    unit_cost=b.unit_cost,
                    consumable_before_expiry=0.0,
                    wastage_qty_p50=float(b.qty_on_hand),
                    wastage_value_p50=float(b.qty_on_hand) * b.unit_cost,
                    wastage_qty_p10=float(b.qty_on_hand),
                    wastage_value_p10=float(b.qty_on_hand) * b.unit_cost,
                    expiry_class="EXPIRED",
                    recommended_action="QUARANTINE_WRITEOFF",
                    action_detail="Batch expired; quarantine and execute inventory write-off.",
                )
            )
            continue

        out50 = p50_map.get(b.id)
        out10 = p10_map.get(b.id)
        wastage_50 = out50.wastage_qty if out50 else 0.0
        wastage_val_50 = out50.wastage_value if out50 else 0.0
        consumable_50 = out50.consumed_before_expiry if out50 else float(b.qty_on_hand)
        wastage_10 = out10.wastage_qty if out10 else wastage_50
        wastage_val_10 = out10.wastage_value if out10 else wastage_val_50

        if wastage_50 > 1e-6 and days_to_exp <= 30:
            exp_class = "RED"
        elif wastage_50 > 1e-6 and days_to_exp <= 90:
            exp_class = "AMBER"
        elif wastage_50 > 1e-6:
            exp_class = "AMBER"
        elif days_to_exp <= 30:
            exp_class = "WATCH"
        else:
            exp_class = "GREEN"

        action = "NONE"
        detail = "Normal FEFO consumption expected well before expiry."
        if exp_class == "WATCH":
            action = "ENFORCE_FEFO"
            detail = f"Expires in {days_to_exp} days; strictly dispense earliest-expiry batch first."
        elif wastage_50 > 1e-6:
            returnable = any(
                sm.accepts_returns and days_to_exp >= sm.return_min_days_before_expiry
                for sm in supplier_options
            )
            if returnable:
                action = "RETURN_OR_EXCHANGE"
                detail = (
                    f"{int(round(wastage_50))} units projected unused before {b.expiry_date}; "
                    "supplier accepts returns/exchange. Halt further orders."
                )
            else:
                action = "LOCAL_PRIORITY_STOP_ORDER"
                detail = (
                    f"{int(round(wastage_50))} units projected unused before {b.expiry_date}; "
                    "prioritize local clinical consumption or external donation and stop replenishment."
                )

        items.append(
            BatchExpiryItem(
                batch_id=b.id,
                facility_id=b.facility_id,
                medicine_id=b.medicine_id,
                batch_no=b.batch_no,
                expiry_date=b.expiry_date,
                days_to_expiry=days_to_exp,
                qty_on_hand=b.qty_on_hand,
                unit_cost=b.unit_cost,
                consumable_before_expiry=consumable_50,
                wastage_qty_p50=wastage_50,
                wastage_value_p50=wastage_val_50,
                wastage_qty_p10=wastage_10,
                wastage_value_p10=wastage_val_10,
                expiry_class=exp_class,
                recommended_action=action,
                action_detail=detail,
            )
        )

    return items
