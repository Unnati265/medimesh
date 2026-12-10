from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: str
    facility_id: Optional[int] = None
    facility_code: Optional[str] = None
    facility_name: Optional[str] = None


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class FacilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    tier: str
    district: str
    latitude: float
    longitude: float
    storage_capacity_units: int
    cold_chain_capable: bool
    operating_days_per_week: int
    is_active: bool


class MedicineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    strength: str
    form: str
    unit_label: str
    ved_class: str
    cold_chain_required: bool
    unit_cost: float
    weight_per_unit_kg: float
    transfer_multiple: int
    min_remaining_shelf_life_days: int
    typical_shelf_life_days: int


class SupplierMedicineOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    supplier_id: int
    medicine_id: int
    unit_price: float
    lead_time_days: int
    moq_units: int
    pack_multiple: int
    reliability: float
    accepts_returns: bool
    return_min_days_before_expiry: int


class SupplierOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_emergency_capable: bool
    emergency_lead_days: int
    emergency_price_premium_pct: float
    medicines: List[SupplierMedicineOut] = []


class VehicleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    capacity_kg: float
    cold_chain: bool
    cost_per_km: float
    is_available: bool
    max_range_km: float


class MetaOut(BaseModel):
    as_of_date: date
    data_version: int
    engine_params: Dict[str, Any]
    ai_mode: str
    ai_model: Optional[str] = None
    last_recompute_at: Optional[datetime] = None


class AuditLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[int] = None
    detail: Dict[str, Any]
    created_at: datetime
