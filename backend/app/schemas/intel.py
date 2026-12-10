from datetime import date
from typing import Dict, List, Optional
from pydantic import BaseModel


class KPIOut(BaseModel):
    total_pairs: int
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    overstock_count: int
    pairs_at_risk: int
    wastage_at_risk_units_before: float
    wastage_at_risk_value_before: float
    wastage_at_risk_units_after: float
    wastage_at_risk_value_after: float
    expired_quarantine_units: int
    expired_quarantine_value: float
    surplus_redistributable_units: int
    surplus_redistributable_value: float
    proposals_count: int
    unmatched_shortages_count: int
    shortages_averted_count: int
    service_level_before_pct: float
    service_level_after_pct: float
    procurement_cost_avoided: float
    aggregate_model_wape: Optional[float] = None
    aggregate_naive_wape: Optional[float] = None


class RiskDriverOut(BaseModel):
    code: str
    label: str
    measured_value: str
    threshold: str
    severity: str


class ActionFeedItem(BaseModel):
    action_type: str  # transfer | order | expiry
    priority: str
    title: str
    subtitle: str
    facility_id: int
    medicine_id: int
    ref_key: Optional[str] = None
    link: str


class RiskRowOut(BaseModel):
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
    usable_stock: int
    mean_daily_demand: float
    trend_pct: float
    confidence: str
    risk_class: str
    is_overstock: bool
    risk_score: float
    p50_stockout_days: Optional[float] = None
    p90_stockout_days: Optional[float] = None
    p10_stockout_days: Optional[float] = None
    lead_time_eff_days: float
    stockout_prob_in_lead: float
    drivers: List[RiskDriverOut]


class SummaryResponse(BaseModel):
    as_of_date: date
    data_version: int
    kpis: KPIOut
    top_risks: List[RiskRowOut]
    actions_today: List[ActionFeedItem]


class RisksResponse(BaseModel):
    as_of_date: date
    data_version: int
    items: List[RiskRowOut]


class DailySeriesPointOut(BaseModel):
    date: date
    qty: float


class ProjectionPointOut(BaseModel):
    day: int
    date: date
    p10_stock: float
    p50_stock: float
    p90_stock: float
    arrivals_qty: float
    expired_qty: float
    demand_p50: float


class ConstraintCheckOut(BaseModel):
    name: str
    passed: bool
    measured: str
    threshold: str
    detail: str


class ProposalBatchOut(BaseModel):
    batch_id: int
    batch_no: str
    qty: int
    expiry_date: date
    wastage_avoided_qty: float


class RedistributionProposalOut(BaseModel):
    proposal_key: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    unit_label: str
    cold_chain_required: bool
    donor_facility_id: int
    donor_code: str
    donor_name: str
    receiver_facility_id: int
    receiver_code: str
    receiver_name: str
    qty: int
    batches: List[ProposalBatchOut]
    vehicle_id: int
    vehicle_name: str
    distance_km: float
    transit_hours: float
    eta_days: float
    trips: int
    transport_cost: float
    edge_score: float
    constraints: List[ConstraintCheckOut]
    receiver_before_p50: Optional[float] = None
    receiver_after_p50: Optional[float] = None
    receiver_before_prob: float
    receiver_after_prob: float
    receiver_before_risk: str
    receiver_after_risk: str
    donor_before_risk: str
    donor_after_risk: str
    donor_after_prob: float
    wastage_avoided_units: float
    wastage_avoided_value: float
    is_expiry_driven: bool


class CandidateRejectionOut(BaseModel):
    donor_facility_id: int
    donor_code: str
    donor_name: str
    first_failing_constraint: str
    reason: str
    constraints: List[ConstraintCheckOut]


class UnmatchedShortageOut(BaseModel):
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    remaining_need_qty: int
    p50_stockout_days: Optional[float] = None
    lead_time_eff_days: float
    risk_class: str
    candidate_rejections: List[CandidateRejectionOut]


class RedistributionResponse(BaseModel):
    as_of_date: date
    data_version: int
    proposals: List[RedistributionProposalOut]
    unmatched_shortages: List[UnmatchedShortageOut]


class ProcurementRecOut(BaseModel):
    recommendation_key: str
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    unit_label: str
    supplier_id: int
    supplier_name: str
    recommended_qty: int
    unit_price: float
    total_cost: float
    is_emergency: bool
    effective_lead_days: float
    order_by_date: date
    urgency: str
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
    reason_codes: List[str]


class ConsolidatedSupplierOut(BaseModel):
    supplier_id: int
    supplier_name: str
    line_count: int
    total_units: int
    total_cost: float
    total_cost_avoided: float
    emergency_lines: int


class ProcurementResponse(BaseModel):
    as_of_date: date
    data_version: int
    total_cost_avoided: float
    recommendations: List[ProcurementRecOut]
    by_supplier: List[ConsolidatedSupplierOut]


class ExpiryBatchRowOut(BaseModel):
    batch_id: int
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    unit_label: str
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
    expiry_class: str
    recommended_action: str
    action_detail: str
    linked_proposal_key: Optional[str] = None


class ExpiryBucketSummary(BaseModel):
    bucket: str  # expired | le_30 | le_60 | le_90
    label: str
    batch_count: int
    total_units: int
    wastage_units_p50: float
    wastage_value_p50: float


class ExpiryResponse(BaseModel):
    as_of_date: date
    data_version: int
    total_wastage_value_before: float
    total_wastage_value_after: float
    expired_quarantine_value: float
    buckets: List[ExpiryBucketSummary]
    items: List[ExpiryBatchRowOut]


class SurplusRowOut(BaseModel):
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    usable_stock_now: int
    retention_target: float
    safety_stock: float
    transferable_surplus_qty: int
    transferable_value: float


class SurplusResponse(BaseModel):
    as_of_date: date
    data_version: int
    items: List[SurplusRowOut]


class HeatmapCellOut(BaseModel):
    facility_id: int
    medicine_id: int
    risk_class: str
    risk_score: float
    is_overstock: bool
    p50_stockout_days: Optional[float] = None
    usable_stock: int


class HeatmapFacilityOut(BaseModel):
    id: int
    code: str
    name: str
    tier: str


class HeatmapMedicineOut(BaseModel):
    id: int
    code: str
    name: str
    ved_class: str


class HeatmapResponse(BaseModel):
    as_of_date: date
    data_version: int
    facilities: List[HeatmapFacilityOut]
    medicines: List[HeatmapMedicineOut]
    cells: List[HeatmapCellOut]


class NetworkNodeOut(BaseModel):
    id: int
    code: str
    name: str
    tier: str
    latitude: float
    longitude: float
    cold_chain_capable: bool
    worst_risk: str
    critical_count: int
    high_count: int
    wastage_value: float


class NetworkEdgeOut(BaseModel):
    id: str
    edge_type: str  # proposed | committed
    status: str
    donor_facility_id: int
    receiver_facility_id: int
    medicine_id: int
    medicine_name: str
    qty: int
    eta_days: float
    cold_chain: bool


class NetworkResponse(BaseModel):
    as_of_date: date
    data_version: int
    nodes: List[NetworkNodeOut]
    edges: List[NetworkEdgeOut]


class BacktestSeriesOut(BaseModel):
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    mean_demand: float
    confidence: str
    model_wape: float
    naive_wape: float
    beats_naive: bool


class ModelQualityResponse(BaseModel):
    as_of_date: date
    data_version: int
    aggregate_model_wape: Optional[float] = None
    aggregate_naive_wape: Optional[float] = None
    eligible_series_count: int
    model_wins_count: int
    series: List[BacktestSeriesOut]


class PairDetailResponse(BaseModel):
    as_of_date: date
    data_version: int
    facility_id: int
    facility_code: str
    facility_name: str
    medicine_id: int
    medicine_code: str
    medicine_name: str
    unit_label: str
    ved_class: str
    cold_chain_required: bool
    risk: RiskRowOut
    after_risk_class: str
    after_p50_stockout_days: Optional[float] = None
    batches: List[ExpiryBatchRowOut]
    history_series: List[DailySeriesPointOut]
    forecast_series: List[DailySeriesPointOut]
    projection_baseline: List[ProjectionPointOut]
    projection_after: List[ProjectionPointOut]
    proposals_inbound: List[RedistributionProposalOut]
    proposals_outbound: List[RedistributionProposalOut]
    unmatched: Optional[UnmatchedShortageOut] = None
    procurement: Optional[ProcurementRecOut] = None
    surplus: Optional[SurplusRowOut] = None
