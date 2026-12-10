from typing import List, Optional
from pydantic import BaseModel, Field

from app.schemas.intel import KPIOut, ProjectionPointOut, RedistributionProposalOut, UnmatchedShortageOut


class StockAdjustmentIn(BaseModel):
    facility_id: int = Field(..., ge=1)
    medicine_id: int = Field(..., ge=1)
    batch_id: Optional[int] = Field(default=None, ge=1)
    delta_qty: Optional[int] = None
    set_qty: Optional[int] = Field(default=None, ge=0)


class ConsumptionMultiplierIn(BaseModel):
    facility_id: Optional[int] = Field(default=None, ge=1)
    medicine_id: Optional[int] = Field(default=None, ge=1)
    multiplier: float = Field(..., ge=0.0, le=10.0)
    start_day: int = Field(default=1, ge=1, le=60)
    duration_days: int = Field(default=60, ge=1, le=60)


class SupplierDelayIn(BaseModel):
    supplier_id: Optional[int] = Field(default=None, ge=1)
    medicine_id: Optional[int] = Field(default=None, ge=1)
    extra_days: int = Field(..., ge=0, le=60)


class TransferOverrideIn(BaseModel):
    proposal_key: Optional[str] = None
    donor_facility_id: Optional[int] = Field(default=None, ge=1)
    receiver_facility_id: Optional[int] = Field(default=None, ge=1)
    medicine_id: Optional[int] = Field(default=None, ge=1)
    qty: int = Field(..., ge=1, le=100000)


class ScenarioRequest(BaseModel):
    stock_adjustments: List[StockAdjustmentIn] = []
    consumption_multipliers: List[ConsumptionMultiplierIn] = []
    supplier_delays: List[SupplierDelayIn] = []
    transfer_overrides: List[TransferOverrideIn] = []
    vehicle_unavailable: List[int] = []
    disable_auto_redistribution: bool = False
    focus_facility_id: Optional[int] = Field(default=None, ge=1)
    focus_medicine_id: Optional[int] = Field(default=None, ge=1)


class ChangedItemOut(BaseModel):
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    baseline_risk: str
    scenario_risk: str
    baseline_p50_days: Optional[float] = None
    scenario_p50_days: Optional[float] = None
    baseline_prob: float
    scenario_prob: float
    baseline_wastage_value: float
    scenario_wastage_value: float


class SimulationResponse(BaseModel):
    simulation_only: bool = True
    baseline_kpis: KPIOut
    scenario_kpis: KPIOut
    changed_items: List[ChangedItemOut]
    scenario_proposals: List[RedistributionProposalOut]
    scenario_unmatched: List[UnmatchedShortageOut]
    override_violations: List[str] = []
    focus_baseline_projection: List[ProjectionPointOut] = []
    focus_scenario_projection: List[ProjectionPointOut] = []
