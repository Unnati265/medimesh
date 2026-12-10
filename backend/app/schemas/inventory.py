from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, model_validator


class BatchOut(BaseModel):
    id: int
    facility_id: int
    medicine_id: int
    batch_no: str
    manufacture_date: date
    expiry_date: date
    qty_received: int
    qty_on_hand: int
    unit_cost: float
    received_date: date
    status: str
    days_to_expiry: int
    expiry_class: str
    wastage_qty_p50: float
    wastage_value_p50: float
    recommended_action: str


class InventorySummaryRow(BaseModel):
    facility_id: int
    facility_code: str
    facility_name: str
    facility_tier: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    ved_class: str
    cold_chain_required: bool
    unit_label: str
    on_hand_total: int
    usable_stock: int
    expired_quarantine_qty: int
    committed_outgoing_qty: int
    committed_inbound_qty: int
    open_po_qty: int
    nearest_expiry: Optional[date] = None
    cover_days: Optional[float] = None
    risk_class: str
    is_overstock: bool
    risk_score: float
    status_tag: str  # low | expiring | surplus | ok
    batch_count: int
    batches: Optional[List[BatchOut]] = None


class InventoryListResponse(BaseModel):
    as_of_date: date
    data_version: int
    total: int
    page: int
    page_size: int
    items: List[InventorySummaryRow]


class BatchReceiveRequest(BaseModel):
    facility_id: int = Field(..., ge=1)
    medicine_id: int = Field(..., ge=1)
    batch_no: str = Field(..., min_length=2, max_length=64)
    manufacture_date: date
    expiry_date: date
    qty: int = Field(..., ge=1, le=100000)
    unit_cost: Optional[float] = Field(default=None, gt=0)
    received_date: Optional[date] = None
    note: Optional[str] = Field(default=None, max_length=240)

    @model_validator(mode="after")
    def _check_dates(self):
        if self.expiry_date <= self.manufacture_date:
            raise ValueError("expiry_date must be strictly after manufacture_date")
        return self


class BatchAdjustRequest(BaseModel):
    batch_id: int = Field(..., ge=1)
    qty_delta: int = Field(..., ge=-100000, le=100000)
    reason: str = Field(..., min_length=3, max_length=240)

    @model_validator(mode="after")
    def _check_nonzero(self):
        if self.qty_delta == 0:
            raise ValueError("qty_delta cannot be zero")
        return self


class WriteOffExpiredRequest(BaseModel):
    batch_ids: Optional[List[int]] = None
    facility_id: Optional[int] = Field(default=None, ge=1)
    note: str = Field(default="Quarantine write-off of expired batch", max_length=240)


class ConsumptionUpsertRequest(BaseModel):
    facility_id: int = Field(..., ge=1)
    medicine_id: int = Field(..., ge=1)
    date: date
    qty_dispensed: int = Field(..., ge=0, le=100000)
    note: Optional[str] = Field(default=None, max_length=240)


class MutationResponse(BaseModel):
    status: str
    data_version: int
    message: str
    detail: Dict[str, Any] = {}


class ImportRowError(BaseModel):
    row_number: int
    field: str
    message: str


class ImportResultOut(BaseModel):
    status: str  # imported | rejected
    total_rows: int
    imported_rows: int
    data_version: int
    errors: List[ImportRowError] = []
