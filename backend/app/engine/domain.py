from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class EngineParams:
    horizon_days: int = 60
    review_period_days: int = 7
    service_z_v: float = 1.65
    service_z_e: float = 1.28
    service_z_d: float = 1.04
    handling_hours: float = 12.0
    road_factor: float = 1.35
    avg_truck_speed_kmh: float = 35.0
    max_transfer_distance_km: float = 150.0
    eta_safety_margin_days: float = 0.25
    min_receiver_shelf_life_buffer_days: int = 7
    procurement_cycle_days: int = 14
    weight_urgency: float = 0.45
    weight_expiry: float = 0.25
    weight_cost: float = 0.15
    weight_speed: float = 0.15
    min_forecast_days: int = 28

    def z_for_ved(self, ved_class: str) -> float:
        if ved_class == "V":
            return self.service_z_v
        if ved_class == "E":
            return self.service_z_e
        return self.service_z_d

    @classmethod
    def from_dict(cls, data: Dict) -> "EngineParams":
        valid_keys = {f for f in cls.__dataclass_fields__}
        filtered = {k: v for k, v in data.items() if k in valid_keys}
        return cls(**filtered)


@dataclass
class FacilityInfo:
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
    is_active: bool = True


@dataclass
class MedicineInfo:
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


@dataclass
class SupplierInfo:
    id: int
    name: str
    is_emergency_capable: bool
    emergency_lead_days: int
    emergency_price_premium_pct: float


@dataclass
class SupplierMedicineInfo:
    supplier_id: int
    medicine_id: int
    unit_price: float
    lead_time_days: int
    moq_units: int
    pack_multiple: int
    reliability: float
    accepts_returns: bool
    return_min_days_before_expiry: int


@dataclass
class VehicleInfo:
    id: int
    name: str
    capacity_kg: float
    cold_chain: bool
    cost_per_km: float
    is_available: bool
    max_range_km: float


@dataclass
class BatchRecord:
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
    status: str  # active | quarantined | depleted


@dataclass
class DailyPoint:
    date: date
    qty_dispensed: int


@dataclass
class CommittedTransferArrival:
    transfer_id: int
    donor_facility_id: int
    receiver_facility_id: int
    medicine_id: int
    batch_id: int
    qty: int
    expiry_date: date
    eta_days: float
    status: str


@dataclass
class OpenPORecord:
    po_id: int
    facility_id: int
    supplier_id: int
    medicine_id: int
    qty: int
    unit_price: float
    expected_date: date
    status: str
    is_emergency: bool


@dataclass
class StockAdjustmentItem:
    facility_id: int
    medicine_id: int
    batch_id: Optional[int] = None
    delta_qty: Optional[int] = None
    set_qty: Optional[int] = None


@dataclass
class ConsumptionMultiplierItem:
    multiplier: float
    facility_id: Optional[int] = None
    medicine_id: Optional[int] = None
    start_day: int = 1
    duration_days: int = 60


@dataclass
class SupplierDelayItem:
    extra_days: int
    supplier_id: Optional[int] = None
    medicine_id: Optional[int] = None


@dataclass
class TransferOverrideItem:
    qty: int
    proposal_key: Optional[str] = None
    donor_facility_id: Optional[int] = None
    receiver_facility_id: Optional[int] = None
    medicine_id: Optional[int] = None


@dataclass
class Scenario:
    stock_adjustments: List[StockAdjustmentItem] = field(default_factory=list)
    consumption_multipliers: List[ConsumptionMultiplierItem] = field(default_factory=list)
    supplier_delays: List[SupplierDelayItem] = field(default_factory=list)
    transfer_overrides: List[TransferOverrideItem] = field(default_factory=list)
    vehicle_unavailable: List[int] = field(default_factory=list)
    disable_auto_redistribution: bool = False


@dataclass
class Snapshot:
    as_of_date: date
    data_version: int
    params: EngineParams
    facilities: Dict[int, FacilityInfo]
    medicines: Dict[int, MedicineInfo]
    suppliers: Dict[int, SupplierInfo]
    supplier_medicines: List[SupplierMedicineInfo]
    vehicles: Dict[int, VehicleInfo]
    batches: List[BatchRecord]
    consumption: Dict[Tuple[int, int], List[DailyPoint]]
    committed_transfers: List[CommittedTransferArrival]
    open_pos: List[OpenPORecord]
    committed_outgoing_by_batch: Dict[int, int] = field(default_factory=dict)
    committed_outgoing_by_pair: Dict[Tuple[int, int], int] = field(default_factory=dict)
