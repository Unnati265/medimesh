from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TransferCreateRequest(BaseModel):
    proposal_key: str = Field(..., min_length=6, max_length=64)


class TransferLineOut(BaseModel):
    id: int
    medicine_id: int
    medicine_code: str
    medicine_name: str
    batch_id: int
    batch_no: str
    qty: int
    expiry_date: date


class TransferOrderOut(BaseModel):
    id: int
    status: str
    donor_facility_id: int
    donor_code: str
    donor_name: str
    receiver_facility_id: int
    receiver_code: str
    receiver_name: str
    vehicle_id: int
    vehicle_name: str
    distance_km: float
    transit_hours: float
    eta_days: float
    transport_cost: float
    proposal_key: str
    rationale: Dict[str, Any]
    created_by: int
    approved_by: Optional[int] = None
    created_at: datetime
    dispatched_at: Optional[datetime] = None
    received_at: Optional[datetime] = None
    lines: List[TransferLineOut]


class TransferActionResponse(BaseModel):
    transfer: TransferOrderOut
    data_version: int


class POCreateRequest(BaseModel):
    recommendation_key: str = Field(..., min_length=6, max_length=64)


class PurchaseOrderLineOut(BaseModel):
    id: int
    medicine_id: int
    medicine_code: str
    medicine_name: str
    qty: int
    unit_price: float
    expected_date: date


class PurchaseOrderOut(BaseModel):
    id: int
    facility_id: int
    facility_code: str
    facility_name: str
    supplier_id: int
    supplier_name: str
    status: str
    created_by: int
    approved_by: Optional[int] = None
    created_at: datetime
    expected_date: date
    is_emergency: bool
    recommendation_key: Optional[str] = None
    total_cost: float
    lines: List[PurchaseOrderLineOut]


class POActionResponse(BaseModel):
    purchase_order: PurchaseOrderOut
    data_version: int
