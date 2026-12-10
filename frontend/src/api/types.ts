export type UserRole = "network_admin" | "approver" | "pharmacist";

export interface User {
  id: number;
  username: string;
  full_name: string;
  role: UserRole;
  facility_id: number | null;
  facility_code: string | null;
  facility_name: string | null;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Facility {
  id: number;
  code: string;
  name: string;
  tier: string;
  district: string;
  latitude: number;
  longitude: number;
  storage_capacity_units: number;
  cold_chain_capable: boolean;
  operating_days_per_week: number;
  is_active: boolean;
}

export interface Medicine {
  id: number;
  code: string;
  name: string;
  strength: string;
  form: string;
  unit_label: string;
  ved_class: "V" | "E" | "D";
  cold_chain_required: boolean;
  unit_cost: number;
  weight_per_unit_kg: number;
  transfer_multiple: number;
  min_remaining_shelf_life_days: number;
  typical_shelf_life_days: number;
}

export interface SupplierMedicine {
  id: number;
  supplier_id: number;
  medicine_id: number;
  unit_price: number;
  lead_time_days: number;
  moq_units: number;
  pack_multiple: number;
  reliability: number;
  accepts_returns: boolean;
  return_min_days_before_expiry: number;
}

export interface Supplier {
  id: number;
  name: string;
  is_emergency_capable: boolean;
  emergency_lead_days: number;
  emergency_price_premium_pct: number;
  medicines: SupplierMedicine[];
}

export interface Vehicle {
  id: number;
  name: string;
  capacity_kg: number;
  cold_chain: boolean;
  cost_per_km: number;
  is_available: boolean;
  max_range_km: number;
}

export interface MetaInfo {
  as_of_date: string;
  data_version: number;
  engine_params: Record<string, number>;
  ai_mode: string;
  ai_model: string | null;
  last_recompute_at: string | null;
}

export interface NetworkKPIs {
  total_pairs: number;
  critical_count: number;
  high_count: number;
  medium_count: number;
  low_count: number;
  overstock_count: number;
  pairs_at_risk: number;
  wastage_at_risk_units_before: number;
  wastage_at_risk_value_before: number;
  wastage_at_risk_units_after: number;
  wastage_at_risk_value_after: number;
  expired_quarantine_units: number;
  expired_quarantine_value: number;
  surplus_redistributable_units: number;
  surplus_redistributable_value: number;
  proposals_count: number;
  unmatched_shortages_count: number;
  shortages_averted_count: number;
  service_level_before_pct: number;
  service_level_after_pct: number;
  procurement_cost_avoided: number;
  aggregate_model_wape: number | null;
  aggregate_naive_wape: number | null;
}

export interface RiskDriver {
  code: string;
  label: string;
  measured_value: string;
  threshold: string;
  severity: string;
}

export interface RiskRow {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  facility_tier: string;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  ved_class: "V" | "E" | "D";
  cold_chain_required: boolean;
  unit_label: string;
  usable_stock: number;
  mean_daily_demand: number;
  trend_pct: number;
  confidence: string;
  risk_class: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  is_overstock: boolean;
  risk_score: number;
  p50_stockout_days: number | null;
  p90_stockout_days: number | null;
  p10_stockout_days: number | null;
  lead_time_eff_days: number;
  stockout_prob_in_lead: number;
  drivers: RiskDriver[];
}

export interface ActionFeedItem {
  action_type: "transfer" | "order" | "expiry";
  priority: string;
  title: string;
  subtitle: string;
  facility_id: number;
  medicine_id: number;
  ref_key: string | null;
  link: string;
}

export interface SummaryResponse {
  as_of_date: string;
  data_version: number;
  kpis: NetworkKPIs;
  top_risks: RiskRow[];
  actions_today: ActionFeedItem[];
}

export interface BatchOut {
  id: number;
  facility_id: number;
  medicine_id: number;
  batch_no: string;
  manufacture_date: string;
  expiry_date: string;
  qty_received: number;
  qty_on_hand: number;
  unit_cost: number;
  received_date: string;
  status: string;
  days_to_expiry: number;
  expiry_class: string;
  wastage_qty_p50: number;
  wastage_value_p50: number;
  recommended_action: string;
}

export interface InventorySummaryRow {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  facility_tier: string;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  ved_class: string;
  cold_chain_required: boolean;
  unit_label: string;
  on_hand_total: number;
  usable_stock: number;
  expired_quarantine_qty: number;
  committed_outgoing_qty: number;
  committed_inbound_qty: number;
  open_po_qty: number;
  nearest_expiry: string | null;
  cover_days: number | null;
  risk_class: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  is_overstock: boolean;
  risk_score: number;
  status_tag: "low" | "expiring" | "surplus" | "ok";
  batch_count: number;
  batches: BatchOut[] | null;
}

export interface InventoryListResponse {
  as_of_date: string;
  data_version: number;
  total: number;
  page: number;
  page_size: number;
  items: InventorySummaryRow[];
}

export interface ExpiryBatchRow {
  batch_id: number;
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  unit_label: string;
  batch_no: string;
  expiry_date: string;
  days_to_expiry: number;
  qty_on_hand: number;
  unit_cost: number;
  consumable_before_expiry: number;
  wastage_qty_p50: number;
  wastage_value_p50: number;
  wastage_qty_p10: number;
  wastage_value_p10: number;
  expiry_class: string;
  recommended_action: string;
  action_detail: string;
  linked_proposal_key: string | null;
}

export interface ExpiryBucketSummary {
  bucket: string;
  label: string;
  batch_count: number;
  total_units: number;
  wastage_units_p50: number;
  wastage_value_p50: number;
}

export interface ExpiryResponse {
  as_of_date: string;
  data_version: number;
  total_wastage_value_before: number;
  total_wastage_value_after: number;
  expired_quarantine_value: number;
  buckets: ExpiryBucketSummary[];
  items: ExpiryBatchRow[];
}

export interface ConstraintCheck {
  name: string;
  passed: boolean;
  measured: string;
  threshold: string;
  detail: string;
}

export interface ProposalBatch {
  batch_id: number;
  batch_no: string;
  qty: number;
  expiry_date: string;
  wastage_avoided_qty: number;
}

export interface RedistributionProposal {
  proposal_key: string;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  unit_label: string;
  cold_chain_required: boolean;
  donor_facility_id: number;
  donor_code: string;
  donor_name: string;
  receiver_facility_id: number;
  receiver_code: string;
  receiver_name: string;
  qty: number;
  batches: ProposalBatch[];
  vehicle_id: number;
  vehicle_name: string;
  distance_km: number;
  transit_hours: number;
  eta_days: number;
  trips: number;
  transport_cost: number;
  edge_score: number;
  constraints: ConstraintCheck[];
  receiver_before_p50: number | null;
  receiver_after_p50: number | null;
  receiver_before_prob: number;
  receiver_after_prob: number;
  receiver_before_risk: string;
  receiver_after_risk: string;
  donor_before_risk: string;
  donor_after_risk: string;
  donor_after_prob: number;
  wastage_avoided_units: number;
  wastage_avoided_value: number;
  is_expiry_driven: boolean;
}

export interface CandidateRejection {
  donor_facility_id: number;
  donor_code: string;
  donor_name: string;
  first_failing_constraint: string;
  reason: string;
  constraints: ConstraintCheck[];
}

export interface UnmatchedShortage {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  remaining_need_qty: number;
  p50_stockout_days: number | null;
  lead_time_eff_days: number;
  risk_class: string;
  candidate_rejections: CandidateRejection[];
}

export interface RedistributionResponse {
  as_of_date: string;
  data_version: number;
  proposals: RedistributionProposal[];
  unmatched_shortages: UnmatchedShortage[];
}

export interface TransferLine {
  id: number;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  batch_id: number;
  batch_no: string;
  qty: number;
  expiry_date: string;
}

export interface TransferOrder {
  id: number;
  status: "requested" | "approved" | "in_transit" | "received" | "rejected" | "cancelled";
  donor_facility_id: number;
  donor_code: string;
  donor_name: string;
  receiver_facility_id: number;
  receiver_code: string;
  receiver_name: string;
  vehicle_id: number;
  vehicle_name: string;
  distance_km: number;
  transit_hours: number;
  eta_days: number;
  transport_cost: number;
  proposal_key: string;
  rationale: Record<string, unknown>;
  created_by: number;
  approved_by: number | null;
  created_at: string;
  dispatched_at: string | null;
  received_at: string | null;
  lines: TransferLine[];
}

export interface ProcurementRec {
  recommendation_key: string;
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  unit_label: string;
  supplier_id: number;
  supplier_name: string;
  recommended_qty: number;
  unit_price: number;
  total_cost: number;
  is_emergency: boolean;
  effective_lead_days: number;
  order_by_date: string;
  urgency: string;
  gap_days: number;
  rop: number;
  order_up_to: number;
  inventory_position: number;
  baseline_qty: number;
  baseline_cost: number;
  baseline_urgency: string;
  baseline_gap_days: number;
  qty_avoided_by_redistribution: number;
  cost_avoided_by_redistribution: number;
  reason_codes: string[];
}

export interface ConsolidatedSupplier {
  supplier_id: number;
  supplier_name: string;
  line_count: number;
  total_units: number;
  total_cost: number;
  total_cost_avoided: number;
  emergency_lines: number;
}

export interface ProcurementResponse {
  as_of_date: string;
  data_version: number;
  total_cost_avoided: number;
  recommendations: ProcurementRec[];
  by_supplier: ConsolidatedSupplier[];
}

export interface PurchaseOrderLine {
  id: number;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  qty: number;
  unit_price: number;
  expected_date: string;
}

export interface PurchaseOrder {
  id: number;
  facility_id: number;
  facility_code: string;
  facility_name: string;
  supplier_id: number;
  supplier_name: string;
  status: string;
  created_by: number;
  approved_by: number | null;
  created_at: string;
  expected_date: string;
  is_emergency: boolean;
  recommendation_key: string | null;
  total_cost: number;
  lines: PurchaseOrderLine[];
}

export interface DailySeriesPoint {
  date: string;
  qty: number;
}

export interface ProjectionPoint {
  day: number;
  date: string;
  p10_stock: number;
  p50_stock: number;
  p90_stock: number;
  arrivals_qty: number;
  expired_qty: number;
  demand_p50: number;
}

export interface SurplusRow {
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  usable_stock_now: number;
  retention_target: number;
  safety_stock: number;
  transferable_surplus_qty: number;
  transferable_value: number;
}

export interface PairDetailResponse {
  as_of_date: string;
  data_version: number;
  facility_id: number;
  facility_code: string;
  facility_name: string;
  medicine_id: number;
  medicine_code: string;
  medicine_name: string;
  unit_label: string;
  ved_class: string;
  cold_chain_required: boolean;
  on_hand_total: number;
  usable_stock: number;
  expired_quarantine_qty: number;
  risk_class: string;
  p50_stockout_days: number | null;
  lead_time_eff_days: number;
  typical_shelf_life_days: number;
  min_remaining_shelf_life_days: number;
  unit_cost: number;
  risk: RiskRow;
  after_risk_class: string;
  after_p50_stockout_days: number | null;
  batches: ExpiryBatchRow[];
  history_series: DailySeriesPoint[];
  forecast_series: DailySeriesPoint[];
  projection_baseline: ProjectionPoint[];
  projection_after: ProjectionPoint[];
  proposals_inbound: RedistributionProposal[];
  proposals_outbound: RedistributionProposal[];
  unmatched: UnmatchedShortage | null;
  procurement: ProcurementRec | null;
  surplus: SurplusRow | null;
  risk_drivers: RiskDriver[];
}

export interface HeatmapResponse {
  as_of_date: string;
  data_version: number;
  facilities: { id: number; code: string; name: string; tier: string }[];
  medicines: { id: number; code: string; name: string; ved_class: string }[];
  cells: {
    facility_id: number;
    medicine_id: number;
    risk_class: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
    risk_score: number;
    is_overstock: boolean;
    p50_stockout_days: number | null;
    usable_stock: number;
  }[];
}

export interface NetworkNode {
  id: number;
  code: string;
  name: string;
  tier: string;
  latitude: number;
  longitude: number;
  cold_chain_capable: boolean;
  worst_risk: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  critical_count: number;
  high_count: number;
  wastage_value: number;
}

export interface NetworkEdge {
  id: string;
  edge_type: "proposed" | "committed";
  status: string;
  donor_facility_id: number;
  receiver_facility_id: number;
  medicine_id: number;
  medicine_name: string;
  qty: number;
  eta_days: number;
  cold_chain: boolean;
}

export interface NetworkResponse {
  as_of_date: string;
  data_version: number;
  nodes: NetworkNode[];
  edges: NetworkEdge[];
}

export interface ModelQualityResponse {
  as_of_date: string;
  data_version: number;
  aggregate_model_wape: number | null;
  aggregate_naive_wape: number | null;
  eligible_series_count: number;
  model_wins_count: number;
  series: {
    facility_id: number;
    facility_code: string;
    facility_name: string;
    medicine_id: number;
    medicine_code: string;
    medicine_name: string;
    mean_demand: number;
    confidence: string;
    model_wape: number;
    naive_wape: number;
    beats_naive: boolean;
  }[];
}

export interface ScenarioRequest {
  stock_adjustments: {
    facility_id: number;
    medicine_id: number;
    batch_id?: number;
    delta_qty?: number;
    set_qty?: number;
  }[];
  consumption_multipliers: {
    facility_id?: number;
    medicine_id?: number;
    multiplier: number;
    start_day?: number;
    duration_days?: number;
  }[];
  supplier_delays: {
    supplier_id?: number;
    medicine_id?: number;
    extra_days: number;
  }[];
  transfer_overrides: {
    proposal_key?: string;
    donor_facility_id?: number;
    receiver_facility_id?: number;
    medicine_id?: number;
    qty: number;
  }[];
  vehicle_unavailable: number[];
  disable_auto_redistribution: boolean;
  focus_facility_id?: number;
  focus_medicine_id?: number;
}

export interface SimulationResponse {
  simulation_only: boolean;
  baseline_kpis: NetworkKPIs;
  scenario_kpis: NetworkKPIs;
  changed_items: {
    facility_id: number;
    facility_code: string;
    facility_name: string;
    medicine_id: number;
    medicine_code: string;
    medicine_name: string;
    baseline_risk: string;
    scenario_risk: string;
    baseline_p50_days: number | null;
    scenario_p50_days: number | null;
    baseline_prob: number;
    scenario_prob: number;
    baseline_wastage_value: number;
    scenario_wastage_value: number;
  }[];
  scenario_proposals: RedistributionProposal[];
  scenario_unmatched: UnmatchedShortage[];
  override_violations: string[];
  focus_baseline_projection: ProjectionPoint[];
  focus_scenario_projection: ProjectionPoint[];
}

export interface FactItem {
  id: string;
  category: string;
  label: string;
  value: string;
}

export interface AIResponse {
  summary: string;
  why: string[];
  affected_facilities: string[];
  recommended_actions: string[];
  caveats: string[];
  cited_fact_ids: string[];
  mode: "llm" | "template";
  validation_passed: boolean;
  fact_pack: FactItem[];
}

export interface ImportResult {
  status: "imported" | "rejected";
  total_rows: number;
  imported_rows: number;
  data_version: number;
  errors: { row_number: number; field: string; message: string }[];
}

export interface MutationResponse {
  status: string;
  data_version: number;
  message: string;
  detail?: Record<string, unknown>;
}

export interface BatchReceiveRequest {
  facility_id: number;
  medicine_id: number;
  batch_no: string;
  manufacture_date: string;
  expiry_date: string;
  qty: number;
  unit_cost?: number;
  received_date?: string;
  note?: string;
}

export interface BatchAdjustRequest {
  batch_id: number;
  qty_delta: number;
  reason: string;
}

export interface WriteOffExpiredRequest {
  batch_ids?: number[];
  facility_id?: number;
  note?: string;
}

export interface ConsumptionUpsertRequest {
  facility_id: number;
  medicine_id: number;
  date: string;
  qty_dispensed: number;
  note?: string;
}

export type ToastKind = "success" | "error" | "info" | "warning";
