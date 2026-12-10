import React, { useState, useMemo } from "react";
import { FlaskConical, RotateCcw, AlertTriangle, TrendingUp, PackageSearch, Truck, ShoppingCart, Boxes, Plus, Minus, Trash2, Sparkles, ExternalLink, ChevronRight, ChevronLeft } from "lucide-react";
import { useSimulation, useFacilities, useMedicines, useVehicles } from "../api/hooks";
import { formatNumber, formatCurrency, cleanSimName } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";
import { Link } from "react-router-dom";
import { Button, Input, Select, Badge, Tabs, TabList, Tab, TabPanels, TabPanel, Card } from "../components/ui/Primitives";

type StockAdjustment = { facility_id: number; medicine_id: number; batch_id?: number; delta_qty?: number; set_qty?: number };
type ConsumptionMultiplier = { facility_id?: number; medicine_id?: number; multiplier: number; start_day: number; duration_days: number };
type SupplierDelay = { supplier_id?: number; medicine_id?: number; extra_days: number };
type TransferOverride = { proposal_key?: string; donor_facility_id?: number; receiver_facility_id?: number; medicine_id?: number; qty: number };

export default function Simulation() {
  const { data: facilities } = useFacilities();
  const { data: medicines } = useMedicines();
  const { data: vehicles } = useVehicles();

  const [scenario, setScenario] = useState<{
    stock_adjustments: StockAdjustment[];
    consumption_multipliers: ConsumptionMultiplier[];
    supplier_delays: SupplierDelay[];
    transfer_overrides: TransferOverride[];
    vehicle_unavailable: number[];
    disable_auto_redistribution: boolean;
    focus_facility_id?: number;
    focus_medicine_id?: number;
  }>({
    stock_adjustments: [],
    consumption_multipliers: [],
    supplier_delays: [],
    transfer_overrides: [],
    vehicle_unavailable: [],
    disable_auto_redistribution: false,
  });

  const [submitted, setSubmitted] = useState(false);
  const [result, setResult] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const activeFacilities = facilities?.filter(f => f.is_active) ?? [];
  const activeMedicines = medicines ?? [];
  const availableVehicles = vehicles?.filter(v => v.is_available) ?? [];

  const runSimulation = async () => {
    setLoading(true);
    try {
      const { mutateAsync } = useSimulation();
      const res = await mutateAsync(scenario);
      setResult(res);
      setSubmitted(true);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const resetScenario = () => {
    setScenario({
      stock_adjustments: [],
      consumption_multipliers: [],
      supplier_delays: [],
      transfer_overrides: [],
      vehicle_unavailable: [],
      disable_auto_redistribution: false,
    });
    setResult(null);
    setSubmitted(false);
  };

  // Stock Adjustments
  const addStockAdjustment = () => {
    setScenario(s => ({
      ...s,
      stock_adjustments: [...s.stock_adjustments, { facility_id: activeFacilities[0]?.id || 1, medicine_id: activeMedicines[0]?.id || 1, delta_qty: 0 }]
    }));
  };

  const updateStockAdjustment = (idx: number, field: keyof StockAdjustment, value: any) => {
    setScenario(s => {
      const newArr = [...s.stock_adjustments];
      newArr[idx] = { ...newArr[idx], [field]: value };
      return { ...s, stock_adjustments: newArr };
    });
  };

  const removeStockAdjustment = (idx: number) => {
    setScenario(s => ({
      ...s,
      stock_adjustments: s.stock_adjustments.filter((_, i) => i !== idx)
    }));
  };

  // Consumption Multipliers
  const addConsumptionMultiplier = () => {
    setScenario(s => ({
      ...s,
      consumption_multipliers: [...s.consumption_multipliers, { multiplier: 1.0, start_day: 1, duration_days: 60 }]
    }));
  };

  const updateConsumptionMultiplier = (idx: number, field: keyof ConsumptionMultiplier, value: any) => {
    setScenario(s => {
      const newArr = [...s.consumption_multipliers];
      newArr[idx] = { ...newArr[idx], [field]: value };
      return { ...s, consumption_multipliers: newArr };
    });
  };

  const removeConsumptionMultiplier = (idx: number) => {
    setScenario(s => ({
      ...s,
      consumption_multipliers: s.consumption_multipliers.filter((_, i) => i !== idx)
    }));
  };

  // Supplier Delays
  const addSupplierDelay = () => {
    setScenario(s => ({
      ...s,
      supplier_delays: [...s.supplier_delays, { extra_days: 0 }]
    }));
  };

  const updateSupplierDelay = (idx: number, field: keyof SupplierDelay, value: any) => {
    setScenario(s => {
      const newArr = [...s.supplier_delays];
      newArr[idx] = { ...newArr[idx], [field]: value };
      return { ...s, supplier_delays: newArr };
    });
  };

  const removeSupplierDelay = (idx: number) => {
    setScenario(s => ({
      ...s,
      supplier_delays: s.supplier_delays.filter((_, i) => i !== idx)
    }));
  };

  // Transfer Overrides
  const addTransferOverride = () => {
    setScenario(s => ({
      ...s,
      transfer_overrides: [...s.transfer_overrides, { qty: 0 }]
    }));
  };

  const updateTransferOverride = (idx: number, field: keyof TransferOverride, value: any) => {
    setScenario(s => {
      const newArr = [...s.transfer_overrides];
      newArr[idx] = { ...newArr[idx], [field]: value };
      return { ...s, transfer_overrides: newArr };
    });
  };

  const removeTransferOverride = (idx: number) => {
    setScenario(s => ({
      ...s,
      transfer_overrides: s.transfer_overrides.filter((_, i) => i !== idx)
    }));
  };

  // Vehicle Unavailable
  const toggleVehicle = (vehicleId: number) => {
    setScenario(s => ({
      ...s,
      vehicle_unavailable: s.vehicle_unavailable.includes(vehicleId)
        ? s.vehicle_unavailable.filter(v => v !== vehicleId)
        : [...s.vehicle_unavailable, vehicleId]
    }));
  };

  const toggleRedistribution = () => {
    setScenario(s => ({ ...s, disable_auto_redistribution: !s.disable_auto_redistribution }));
  };

  if (!submitted) {
    return (
      <div className="space-y-6">
        {/* Header */}
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-txt flex items-center gap-2">
              <FlaskConical className="w-7 h-7 text-ai" />
              What-If Simulation
            </h1>
            <p className="text-muted text-sm">Test scenarios against the current network state without modifying data</p>
          </div>
        </div>

        {/* Scenario Form */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Panel - Inputs */}
          <div className="lg:col-span-2 space-y-6">
            {/* Stock Adjustments */}
            <Card className="p-4">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-txt flex items-center gap-2">
                  <PackageSearch className="w-5 h-5 text-ai" />
                  Stock Adjustments
                </h2>
                <Button size="sm" variant="outline" onClick={addStockAdjustment}>
                  <Plus className="w-4 h-4" /> Add
                </Button>
              </div>
              {scenario.stock_adjustments.length === 0 ? (
                <p className="text-sm text-muted text-center py-4">No stock adjustments defined</p>
              ) : (
                <div className="space-y-3">
                  {scenario.stock_adjustments.map((adj, idx) => (
                    <div key={idx} className="p-3 rounded-lg bg-ink border border-hairline flex flex-col sm:flex-row gap-3">
                      <Select
                        value={String(adj.facility_id)}
                        onChange={(e) => updateStockAdjustment(idx, "facility_id", Number(e.target.value))}
                        options={activeFacilities.map(f => ({ value: String(f.id), label: `${f.code} - ${f.name}` }))}
                        placeholder="Facility"
                        className="flex-1"
                      />
                      <Select
                        value={String(adj.medicine_id)}
                        onChange={(e) => updateStockAdjustment(idx, "medicine_id", Number(e.target.value))}
                        options={activeMedicines.map(m => ({ value: String(m.id), label: `${m.code} - ${m.name}` }))}
                        placeholder="Medicine"
                        className="flex-1"
                      />
                      <Input
                        type="number"
                        placeholder="Delta Qty"
                        value={adj.delta_qty ?? ""}
                        onChange={(e) => updateStockAdjustment(idx, "delta_qty", e.target.value ? Number(e.target.value) : undefined)}
                        className="w-32"
                      />
                      <Input
                        type="number"
                        placeholder="Set Qty"
                        value={adj.set_qty ?? ""}
                        onChange={(e) => updateStockAdjustment(idx, "set_qty", e.target.value ? Number(e.target.value) : undefined)}
                        className="w-32"
                      />
                      <Button variant="ghost" size="sm" onClick={() => removeStockAdjustment(idx)} className="text-risk-critical">
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {/* Consumption Multipliers */}
            <Card className="p-4">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-txt flex items-center gap-2">
                  <TrendingUp className="w-5 h-5 text-ai" />
                  Consumption Multipliers
                </h2>
                <Button size="sm" variant="outline" onClick={addConsumptionMultiplier}>
                  <Plus className="w-4 h-4" /> Add
                </Button>
              </div>
              {scenario.consumption_multipliers.length === 0 ? (
                <p className="text-sm text-muted text-center py-4">No consumption multipliers defined</p>
              ) : (
                <div className="space-y-3">
                  {scenario.consumption_multipliers.map((cm, idx) => (
                    <div key={idx} className="p-3 rounded-lg bg-ink border border-hairline flex flex-col sm:flex-row gap-3">
                      <Select
                        value={cm.facility_id ? String(cm.facility_id) : ""}
                        onChange={(e) => updateConsumptionMultiplier(idx, "facility_id", e.target.value ? Number(e.target.value) : undefined)}
                        options={[{ value: "", label: "All Facilities" }, ...activeFacilities.map(f => ({ value: String(f.id), label: f.code }))]}
                        placeholder="Facility (optional)"
                        className="flex-1"
                      />
                      <Select
                        value={cm.medicine_id ? String(cm.medicine_id) : ""}
                        onChange={(e) => updateConsumptionMultiplier(idx, "medicine_id", e.target.value ? Number(e.target.value) : undefined)}
                        options={[{ value: "", label: "All Medicines" }, ...activeMedicines.map(m => ({ value: String(m.id), label: m.code }))]}
                        placeholder="Medicine (optional)"
                        className="flex-1"
                      />
                      <Input
                        type="number" step="0.1" min="0"
                        placeholder="Multiplier"
                        value={cm.multiplier}
                        onChange={(e) => updateConsumptionMultiplier(idx, "multiplier", Number(e.target.value))}
                        className="w-28"
                      />
                      <Input
                        type="number" min="1"
                        placeholder="Start Day"
                        value={cm.start_day}
                        onChange={(e) => updateConsumptionMultiplier(idx, "start_day", Number(e.target.value))}
                        className="w-28"
                      />
                      <Input
                        type="number" min="1"
                        placeholder="Duration"
                        value={cm.duration_days}
                        onChange={(e) => updateConsumptionMultiplier(idx, "duration_days", Number(e.target.value))}
                        className="w-28"
                      />
                      <Button variant="ghost" size="sm" onClick={() => removeConsumptionMultiplier(idx)} className="text-risk-critical">
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {/* Supplier Delays */}
            <Card className="p-4">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-txt flex items-center gap-2">
                  <Truck className="w-5 h-5 text-ai" />
                  Supplier Delays
                </h2>
                <Button size="sm" variant="outline" onClick={addSupplierDelay}>
                  <Plus className="w-4 h-4" /> Add
                </Button>
              </div>
              {scenario.supplier_delays.length === 0 ? (
                <p className="text-sm text-muted text-center py-4">No supplier delays defined</p>
              ) : (
                <div className="space-y-3">
                  {scenario.supplier_delays.map((sd, idx) => (
                    <div key={idx} className="p-3 rounded-lg bg-ink border border-hairline flex flex-col sm:flex-row gap-3">
                      <Select
                        value={sd.supplier_id ? String(sd.supplier_id) : ""}
                        onChange={(e) => updateSupplierDelay(idx, "supplier_id", e.target.value ? Number(e.target.value) : undefined)}
                        options={[
                          { value: "", label: "All Suppliers" },
                          { value: "1", label: "Central Medical Stores" },
                          { value: "2", label: "Regional Distributor Mysuru" },
                          { value: "3", label: "Cold Chain Biologics" },
                        ]}
                        placeholder="Supplier (optional)"
                        className="flex-1"
                      />
                      <Select
                        value={sd.medicine_id ? String(sd.medicine_id) : ""}
                        onChange={(e) => updateSupplierDelay(idx, "medicine_id", e.target.value ? Number(e.target.value) : undefined)}
                        options={[{ value: "", label: "All Medicines" }, ...activeMedicines.map(m => ({ value: String(m.id), label: m.code }))]}
                        placeholder="Medicine (optional)"
                        className="flex-1"
                      />
                      <Input
                        type="number" min="0"
                        placeholder="Extra Days"
                        value={sd.extra_days}
                        onChange={(e) => updateSupplierDelay(idx, "extra_days", Number(e.target.value))}
                        className="w-28"
                      />
                      <Button variant="ghost" size="sm" onClick={() => removeSupplierDelay(idx)} className="text-risk-critical">
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {/* Transfer Overrides */}
            <Card className="p-4">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-txt flex items-center gap-2">
                  <Boxes className="w-5 h-5 text-ai" />
                  Transfer Overrides
                </h2>
                <Button size="sm" variant="outline" onClick={addTransferOverride}>
                  <Plus className="w-4 h-4" /> Add
                </Button>
              </div>
              {scenario.transfer_overrides.length === 0 ? (
                <p className="text-sm text-muted text-center py-4">No transfer overrides defined</p>
              ) : (
                <div className="space-y-3">
                  {scenario.transfer_overrides.map((to, idx) => (
                    <div key={idx} className="p-3 rounded-lg bg-ink border border-hairline flex flex-col sm:flex-row gap-3">
                      <Input
                        type="text"
                        placeholder="Proposal Key (optional)"
                        value={to.proposal_key || ""}
                        onChange={(e) => updateTransferOverride(idx, "proposal_key", e.target.value || undefined)}
                        className="flex-1"
                      />
                      <Select
                        value={to.donor_facility_id ? String(to.donor_facility_id) : ""}
                        onChange={(e) => updateTransferOverride(idx, "donor_facility_id", e.target.value ? Number(e.target.value) : undefined)}
                        options={[{ value: "", label: "Donor (optional)" }, ...activeFacilities.map(f => ({ value: String(f.id), label: f.code }))]}
                        placeholder="Donor"
                        className="flex-1"
                      />
                      <Select
                        value={to.receiver_facility_id ? String(to.receiver_facility_id) : ""}
                        onChange={(e) => updateTransferOverride(idx, "receiver_facility_id", e.target.value ? Number(e.target.value) : undefined)}
                        options={[{ value: "", label: "Receiver (optional)" }, ...activeFacilities.map(f => ({ value: String(f.id), label: f.code }))]}
                        placeholder="Receiver"
                        className="flex-1"
                      />
                      <Select
                        value={to.medicine_id ? String(to.medicine_id) : ""}
                        onChange={(e) => updateTransferOverride(idx, "medicine_id", e.target.value ? Number(e.target.value) : undefined)}
                        options={[{ value: "", label: "Medicine (optional)" }, ...activeMedicines.map(m => ({ value: String(m.id), label: m.code }))]}
                        placeholder="Medicine"
                        className="flex-1"
                      />
                      <Input
                        type="number" min="1"
                        placeholder="Qty"
                        value={to.qty}
                        onChange={(e) => updateTransferOverride(idx, "qty", Number(e.target.value))}
                        className="w-24"
                      />
                      <Button variant="ghost" size="sm" onClick={() => removeTransferOverride(idx)} className="text-risk-critical">
                        <Trash2 className="w-4 h-4" />
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {/* Vehicle Unavailable */}
            <Card className="p-4">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-txt flex items-center gap-2">
                  <Truck className="w-5 h-5 text-ai" />
                  Vehicles Unavailable
                </h2>
              </div>
              <div className="flex flex-wrap gap-2">
                {availableVehicles.map((v) => (
                  <label key={v.id} className={`inline-flex items-center gap-2 px-3 py-2 rounded-lg border transition-colors cursor-pointer ${scenario.vehicle_unavailable.includes(v.id) ? "border-ai bg-ai/10 text-ai" : "border-hairline text-muted hover:border-ai hover:bg-raised"}`}>
                    <input
                      type="checkbox"
                      checked={scenario.vehicle_unavailable.includes(v.id)}
                      onChange={() => toggleVehicle(v.id)}
                      className="w-4 h-4 text-ai border-hairline rounded"
                    />
                    <span className="text-sm">{v.name}</span>
                  </label>
                ))}
              </div>
            </Card>

            {/* Disable Auto Redistribution */}
            <Card className="p-4">
              <label className="flex items-center gap-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={scenario.disable_auto_redistribution}
                  onChange={() => toggleRedistribution()}
                  className="w-5 h-5 text-ai border-hairline rounded"
                />
                <div>
                  <p className="font-medium text-txt">Disable Auto Redistribution</p>
                  <p className="text-sm text-muted">Only apply forced transfer overrides, skip automatic redistribution engine</p>
                </div>
              </label>
            </Card>

            {/* Focus Pair */}
            <Card className="p-4">
              <h2 className="font-semibold text-txt mb-3 flex items-center gap-2">
                <Sparkles className="w-5 h-5 text-ai" />
                Focus Pair (Optional)
              </h2>
              <div className="grid grid-cols-2 gap-3">
                <Select
                  value={scenario.focus_facility_id ? String(scenario.focus_facility_id) : ""}
                  onChange={(e) => setScenario(s => ({ ...s, focus_facility_id: e.target.value ? Number(e.target.value) : undefined }))}
                  options={[{ value: "", label: "Facility" }, ...activeFacilities.map(f => ({ value: String(f.id), label: f.code }))]}
                  placeholder="Facility"
                />
                <Select
                  value={scenario.focus_medicine_id ? String(scenario.focus_medicine_id) : ""}
                  onChange={(e) => setScenario(s => ({ ...s, focus_medicine_id: e.target.value ? Number(e.target.value) : undefined }))}
                  options={[{ value: "", label: "Medicine" }, ...activeMedicines.map(m => ({ value: String(m.id), label: m.code }))]}
                  placeholder="Medicine"
                />
              </div>
            </Card>

            {/* Actions */}
            <div className="flex gap-3">
              <Button onClick={runSimulation} disabled={loading} className="flex-1" size="lg">
                {loading ? (
                  <>
                    <svg className="animate-spin -ml-1 mr-2 h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                    </svg>
                    Running Simulation…
                  </>
                ) : (
                  <>
                    <FlaskConical className="w-5 h-5 mr-2" />
                    Run Simulation
                  </>
                )}
              </Button>
              <Button variant="outline" onClick={resetScenario} className="px-6">
                <RotateCcw className="w-5 h-5 mr-2" />
                Reset
              </Button>
            </div>
          </div>

          {/* Right Panel - Quick Actions */}
          <div className="space-y-6">
            <Card className="p-4">
              <h3 className="font-semibold text-txt mb-4">Quick Scenarios</h3>
              <div className="space-y-2">
                <QuickScenarioButton
                  title="Demand Surge +40%"
                  description="Apply 1.4x consumption multiplier to all facilities"
                  onClick={() => {
                    setScenario(s => ({
                      ...s,
                      consumption_multipliers: [{ multiplier: 1.4, start_day: 1, duration_days: 60 }]
                    }));
                    runSimulation();
                  }}
                />
                <QuickScenarioButton
                  title="Supply Delay +3 Days"
                  description="Add 3 days to all supplier lead times"
                  onClick={() => {
                    setScenario(s => ({
                      ...s,
                      supplier_delays: [{ extra_days: 3 }]
                    }));
                    runSimulation();
                  }}
                />
                <QuickScenarioButton
                  title="Vehicle Breakdown"
                  description="Mark first vehicle as unavailable"
                  onClick={() => {
                    if (availableVehicles.length > 0) {
                      setScenario(s => ({ ...s, vehicle_unavailable: [availableVehicles[0].id] }));
                      runSimulation();
                    }
                  }}
                />
                <QuickScenarioButton
                  title="Disable Redistribution"
                  description="Test without automatic transfers"
                  onClick={() => {
                    setScenario(s => ({ ...s, disable_auto_redistribution: true }));
                    runSimulation();
                  }}
                />
              </div>
            </Card>
          </div>
        </div>

        {result && (
          <SimulationResults result={result} />
        )}
      </div>
  );
}

function QuickScenarioButton({ title, description, onClick }: { title: string; description: string; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className="w-full p-3 rounded-lg border border-hairline bg-ink hover:bg-raised text-left transition-colors"
    >
      <p className="font-medium text-txt">{title}</p>
      <p className="text-xs text-muted">{description}</p>
    </button>
  );
}

function SimulationResults({ result }: { result: any }) {
  const baseline = result.baseline_kpis;
  const scenario = result.scenario_kpis;
  const changed = result.changed_items ?? [];
  const violations = result.override_violations ?? [];

  return (
    <div className="space-y-6 mt-6 border-t border-hairline pt-6">
      <h2 className="text-xl font-bold text-txt flex items-center gap-2">
        <RotateCcw className="w-6 h-6 text-ai" />
        Simulation Results
      </h2>

      {/* KPI Comparison */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCompareCard title="Pairs at Risk" baseline={baseline.pairs_at_risk} scenario={scenario.pairs_at_risk} lowerIsBetter />
        <KpiCompareCard title="Critical" baseline={baseline.critical_count} scenario={scenario.critical_count} lowerIsBetter />
        <KpiCompareCard title="High" baseline={baseline.high_count} scenario={scenario.high_count} lowerIsBetter />
        <KpiCompareCard title="Service Level" baseline={`${baseline.service_level_before_pct.toFixed(1)}%`} scenario={`${scenario.service_level_before_pct.toFixed(1)}%`} higherIsBetter isPercent />
        <KpiCompareCard title="Wastage Value" baseline={formatCurrency(baseline.wastage_at_risk_value_before)} scenario={formatCurrency(scenario.wastage_at_risk_value_before)} lowerIsBetter isCurrency />
        <KpiCompareCard title="Proposals" baseline={baseline.proposals_count} scenario={scenario.proposals_count} />
        <KpiCompareCard title="Unmatched" baseline={baseline.unmatched_shortages_count} scenario={scenario.unmatched_shortages_count} lowerIsBetter />
        <KpiCompareCard title="Proc. Avoided" baseline={formatCurrency(baseline.procurement_cost_avoided)} scenario={formatCurrency(scenario.procurement_cost_avoided)} higherIsBetter isCurrency />
      </div>

      {/* Constraint Violations */}
      {violations.length > 0 && (
        <Card className="p-4 border-risk-critical/30">
          <h3 className="font-semibold text-risk-critical mb-3 flex items-center gap-2">
            <AlertTriangle className="w-5 h-5" />
            Constraint Violations
          </h3>
          <ul className="space-y-1">
            {violations.map((v, i) => (
              <li key={i} className="text-sm text-risk-critical flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 flex-shrink-0" />
                {v}
              </li>
            ))}
          </ul>
        </Card>
      )}

      {/* Changed Items */}
      {changed.length > 0 && (
        <Card className="p-4">
          <h3 className="font-semibold text-txt mb-3">Changed Pairs ({changed.length})</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-hairline text-left text-xs font-semibold text-muted uppercase tracking-wider">
                  <th className="p-2">Facility</th>
                  <th className="p-2">Medicine</th>
                  <th className="p-2">Risk</th>
                  <th className="p-2">P50 Days</th>
                  <th className="p-2">Stockout %</th>
                  <th className="p-2">Wastage Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {changed.slice(0, 20).map((c, i) => {
                  const riskChange = c.baseline_risk !== c.scenario_risk;
                  const riskCfg = RISK_COLORS[(c.scenario_risk in RISK_COLORS ? c.scenario_risk : "LOW") as RiskClass];
                  return (
                    <tr key={i} className="hover:bg-raised/50">
                      <td className="p-2">{c.facility_code}</td>
                      <td className="p-2">{c.medicine_code}</td>
                      <td className="p-2">
                        <Badge variant={c.scenario_risk === "CRITICAL" ? "critical" : c.scenario_risk === "HIGH" ? "warning" : c.scenario_risk === "MEDIUM" ? "info" : "success"}>
                          {c.scenario_risk}
                        </Badge>
                        {riskChange && <span className="ml-1 text-xs text-ai">({c.baseline_risk}→)</span>}
                      </td>
                      <td className="p-2">
                        {c.scenario_p50_days !== null && c.scenario_p50_days !== undefined ? (
                          <span className={c.scenario_p50_days <= 7 ? "text-risk-high" : "text-txt"}>
                            {c.scenario_p50_days.toFixed(1)}
                          </span>
                        ) : "—"}
                        {c.baseline_p50_days !== null && c.baseline_p50_days !== undefined && (
                          <span className="ml-1 text-xs text-muted">({c.baseline_p50_days.toFixed(1)})</span>
                        )}
                      </td>
                      <td className="p-2">
                        {(c.scenario_prob * 100).toFixed(1)}%
                        <span className="ml-1 text-xs text-muted">({(c.baseline_prob * 100).toFixed(1)}%)</span>
                      </td>
                      <td className="p-2">
                        {formatCurrency(c.scenario_wastage_value)}
                        <span className="ml-1 text-xs text-muted">({formatCurrency(c.baseline_wastage_value)})</span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {changed.length > 20 && (
            <p className="text-sm text-muted mt-3 text-center">Showing 20 of {changed.length} changed pairs</p>
          )}
        </Card>
      )}

      {/* Focus Projections */}
      {result.focus_baseline_projection && result.focus_scenario_projection && (
        <Card className="p-4">
          <h3 className="font-semibold text-txt mb-3">Focus Pair Projections</h3>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div>
              <p className="text-sm font-medium text-muted mb-2">Baseline</p>
              <ProjectionMiniChart data={result.focus_baseline_projection} />
            </div>
            <div>
              <p className="text-sm font-medium text-muted mb-2">Scenario</p>
              <ProjectionMiniChart data={result.focus_scenario_projection} />
            </div>
          </div>
        </Card>
      )}

      {/* Scenario Proposals */}
      {result.scenario_proposals && result.scenario_proposals.length > 0 && (
        <Card className="p-4">
          <h3 className="font-semibold text-txt mb-3">Scenario Proposals ({result.scenario_proposals.length})</h3>
          <div className="space-y-3">
            {result.scenario_proposals.slice(0, 5).map((p: any) => (
              <div key={p.proposal_key} className="p-3 rounded-lg bg-ink border border-hairline">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Badge variant={p.is_expiry_driven ? "info" : "warning"} className="text-[10px]">
                      {p.is_expiry_driven ? "Expiry" : "Shortage"}
                    </Badge>
                    <span className="font-medium">{p.donor_code} → {p.receiver_code}</span>
                    <span className="text-muted">{p.medicine_code}</span>
                    <Badge variant={p.receiver_after_risk === "CRITICAL" ? "critical" : p.receiver_after_risk === "HIGH" ? "warning" : "success"} className="text-[10px]">
                      {p.receiver_before_risk} → {p.receiver_after_risk}
                    </Badge>
                  </div>
                  <div className="text-right text-sm text-muted">
                    <p>{p.qty} units • {p.eta_days.toFixed(1)}d</p>
                    <p>{formatCurrency(p.transport_cost)}</p>
                  </div>
                </div>
              </div>
              ))}
            {result.scenario_proposals.length > 5 && (
              <p className="text-sm text-muted text-center mt-2">+{result.scenario_proposals.length - 5} more proposals</p>
            )}
          </div>
        </Card>
      )}

      {/* Scenario Unmatched */}
      {result.scenario_unmatched && result.scenario_unmatched.length > 0 && (
        <Card className="p-4 border-risk-critical/30">
          <h3 className="font-semibold text-risk-critical mb-3 flex items-center gap-2">
            <AlertTriangle className="w-5 h-5" />
            Unmatched Shortages ({result.scenario_unmatched.length})
          </h3>
          <div className="space-y-2">
            {result.scenario_unmatched.slice(0, 5).map((u: any, i: number) => (
              <div key={i} className="p-2 rounded bg-ink border border-hairline text-sm">
                <div className="flex justify-between">
                  <span className="font-medium">{u.facility_code} / {u.medicine_code}</span>
                  <Badge variant="critical" className="text-[10px]">{u.remaining_need_qty} units unmet</Badge>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

function KpiCompareCard({ title, baseline, scenario, lowerIsBetter, higherIsBetter, isPercent, isCurrency }: { title: string; baseline: string | number; scenario: string | number; lowerIsBetter?: boolean; higherIsBetter?: boolean; isPercent?: boolean; isCurrency?: boolean }) {
  const b = typeof baseline === "string" ? baseline : formatNumber(baseline);
  const s = typeof scenario === "string" ? scenario : formatNumber(scenario);
  const bNum = typeof baseline === "number" ? baseline : parseFloat(String(baseline).replace(/[^0-9.-]/g, ""));
  const sNum = typeof scenario === "number" ? scenario : parseFloat(String(scenario).replace(/[^0-9.-]/g, ""));

  let improved = false;
  let worse = false;
  if (lowerIsBetter && !isNaN(bNum) && !isNaN(sNum)) improved = sNum < bNum;
  else if (higherIsBetter && !isNaN(bNum) && !isNaN(sNum)) improved = sNum > bNum;
  else if (lowerIsBetter) worse = sNum > bNum;
  else if (higherIsBetter) worse = sNum < bNum;

  return (
    <Card className="p-4">
      <p className="text-xs font-medium text-muted uppercase tracking-wide">{title}</p>
      <div className="flex items-baseline justify-between mt-2">
        <div className="text-right">
          <p className="text-sm text-muted">Baseline</p>
          <p className={`text-xl font-bold ${worse ? "text-risk-high" : "text-txt"}`}>{b}</p>
        </div>
        <div className="mx-2 flex items-center">
          {improved ? <ChevronRight className="w-5 h-5 text-risk-low" /> : worse ? <ChevronRight className="w-5 h-5 text-risk-high" /> : <ChevronRight className="w-5 h-5 text-muted" />}
        </div>
        <div>
          <p className="text-sm text-muted">Scenario</p>
          <p className={`text-xl font-bold ${improved ? "text-risk-low" : "text-txt"}`}>{s}</p>
        </div>
      </div>
    </Card>
  );
}

function ProjectionMiniChart({ data }: { data: any[] }) {
  if (!data.length) return <div className="h-32 flex items-center justify-center text-muted">No data</div>;
  const maxStock = Math.max(...data.map(d => d.p50_stock));
  return (
    <div className="h-32 relative">
      <svg viewBox="0 0 100 100" className="w-full h-full" preserveAspectRatio="none">
        <polyline
          fill="none"
          stroke="#FF9F43"
          strokeWidth="2"
          points={data.map((d, i) => `${(i / (data.length - 1)) * 100},${100 - (d.p50_stock / (maxStock || 1)) * 80}`).join(" ")}
        />
      </svg>
    </div>
  );
}

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`bg-surface border border-hairline rounded-xl ${className}`}>{children}</div>;
}

function Select({ value, onChange, options, placeholder, className = "" }) {
  return (
    <select value={value} onChange={onChange} className={`w-full px-3 py-2 rounded-lg border border-hairline bg-ink text-txt placeholder:text-muted focus:outline-none focus:border-ai focus:ring-1 focus:ring-ai transition-colors min-h-[44px] ${className}`}>
      <option value="">{placeholder}</option>
      {options.map((opt) => (
        <option key={opt.value} value={opt.value}>{opt.label}</option>
      ))}
    </select>
  );
}

function Input({ type = "text", placeholder, value, onChange, className = "", ...props }: any) {
  return (
    <input
      type={type}
      placeholder={placeholder}
      value={value}
      onChange={onChange}
      className={`w-full px-3 py-2 rounded-lg border border-hairline bg-ink text-txt placeholder:text-muted focus:outline-none focus:border-ai focus:ring-1 focus:ring-ai transition-colors min-h-[44px] ${className}`}
      {...props}
    />
  );
}

function Button({ children, onClick, disabled, variant = "primary", size = "md", className = "", type = "button", ...props }: any) {
  const base = "inline-flex items-center justify-center gap-2 font-semibold rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed";
  const variants = {
    primary: "bg-ai text-ink hover:bg-ai/90",
    outline: "border border-hairline bg-ink hover:bg-raised text-txt",
    ghost: "bg-transparent hover:bg-raised text-txt",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs min-h-[36px]",
    md: "px-4 py-2 text-sm min-h-[44px]",
    lg: "px-6 py-3 text-base min-h-[48px]",
  };
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`${base} ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

function Badge({ children, variant = "info", className = "" }: any) {
  const variants = {
    critical: "bg-risk-critical/15 text-risk-critical border-risk-critical/30",
    warning: "bg-risk-high/15 text-risk-high border-risk-high/30",
    info: "bg-ai/15 text-ai border-ai/30",
    success: "bg-risk-low/15 text-risk-low border-risk-low/30",
  };
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium border ${variants[variant]} ${className}`}>
      {children}
    </span>
  );
}
}