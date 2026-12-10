// @ts-nocheck
import React from "react";
import { Settings, FlaskConical, TrendingUp, AlertTriangle, PackageSearch, Truck, ShoppingCart, Boxes, RotateCcw, Database, Shield, Sparkles, ExternalLink } from "lucide-react";
import { useModelQuality } from "../api/hooks";
import { formatNumber, formatCurrency } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";
import { Tabs, TabList, Tab, TabPanels, TabPanel } from "../components/ui/Primitives";

const engineParams = {
  horizon_days: 60,
  review_period_days: 7,
  service_z_v: 1.65,
  service_z_e: 1.28,
  service_z_d: 1.04,
  handling_hours: 12.0,
  road_factor: 1.35,
  avg_truck_speed_kmh: 35.0,
  max_transfer_distance_km: 150.0,
  eta_safety_margin_days: 0.25,
  min_receiver_shelf_life_buffer_days: 7,
  procurement_cycle_days: 14,
  weight_urgency: 0.45,
  weight_expiry: 0.25,
  weight_cost: 0.15,
  weight_speed: 0.15,
  min_forecast_days: 28,
};

const paramGroups = [
  {
    title: "Forecast & Risk",
    icon: TrendingUp,
    params: [
      { key: "horizon_days", label: "Forecast Horizon (days)", description: "Number of days to project forward" },
      { key: "review_period_days", label: "Review Period (days)", description: "Reorder review cycle" },
      { key: "min_forecast_days", label: "Min Forecast Days", description: "Minimum history for reliable forecast" },
      { key: "service_z_v", label: "Service Level Z (Vital)", description: "Z-score for V-class items (95%)" },
      { key: "service_z_e", label: "Service Level Z (Essential)", description: "Z-score for E-class items (90%)" },
      { key: "service_z_d", label: "Service Level Z (Desirable)", description: "Z-score for D-class items (85%)" },
    ],
  },
  {
    title: "Transport & Logistics",
    icon: Truck,
    params: [
      { key: "handling_hours", label: "Handling Hours", description: "Loading/unloading buffer time" },
      { key: "road_factor", label: "Road Factor", description: "Crow-flies to road distance multiplier" },
      { key: "avg_truck_speed_kmh", label: "Avg Truck Speed (km/h)", description: "Average vehicle speed" },
      { key: "max_transfer_distance_km", label: "Max Transfer Distance (km)", description: "Hard limit for redistribution" },
      { key: "eta_safety_margin_days", label: "ETA Safety Margin (days)", description: "Buffer before predicted stockout" },
    ],
  },
  {
    title: "Inventory & Expiry",
    icon: PackageSearch,
    params: [
      { key: "min_receiver_shelf_life_buffer_days", label: "Receiver Shelf-Life Buffer (days)", description: "Minimum days after arrival before expiry" },
      { key: "procurement_cycle_days", label: "Procurement Cycle (days)", description: "Order-to-delivery cycle for procurement" },
    ],
  },
  {
    title: "Redistribution Weights (Edge Score)",
    icon: RotateCcw,
    params: [
      { key: "weight_urgency", label: "Urgency Weight", description: "Stockout urgency component" },
      { key: "weight_expiry", label: "Expiry Weight", description: "Wastage avoidance component" },
      { key: "weight_cost", label: "Cost Weight", description: "Transport cost efficiency component" },
      { key: "weight_speed", label: "Speed Weight", description: "Transit time component" },
    ],
  },
];

export default function ModelAssumptions() {
  const { data, isLoading } = useModelQuality();

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-txt flex items-center gap-2">
            <Settings className="w-7 h-7 text-ai" />
            Model &amp; Assumptions
          </h1>
          <p className="text-muted text-sm">Engine parameters, forecast quality, and algorithmic assumptions</p>
        </div>
      </div>

      {/* Engine Parameters */}
      <section className="space-y-6" aria-labelledby="params-heading">
        <h2 id="params-heading" className="text-xl font-bold text-txt flex items-center gap-2">
          <FlaskConical className="w-6 h-6 text-ai" />
          Engine Parameters
        </h2>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {paramGroups.map((group, gIdx) => (
            <Card key={gIdx} className="p-4">
              <h3 className="font-semibold text-txt mb-4 flex items-center gap-2">
                <group.icon className="w-5 h-5 text-ai" />
                {group.title}
              </h3>
              <dl className="space-y-3">
                {group.params.map((p, pIdx) => (
                  <div key={pIdx} className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 p-3 rounded-lg bg-ink border border-hairline">
                    <div className="flex-1">
                      <dt className="font-medium text-txt">{p.label}</dt>
                      <dd className="text-xs text-muted mt-0.5">{p.description}</dd>
                    </div>
                    <dd className="font-mono text-lg text-ai whitespace-nowrap">
                      {engineParams[p.key as keyof typeof engineParams]}
                    </dd>
                  </div>
                ))}
              </dl>
            </Card>
          ))}
        </div>
      </section>

      {/* Model Quality */}
      <section className="space-y-6" aria-labelledby="quality-heading">
        <h2 id="quality-heading" className="text-xl font-bold text-txt flex items-center gap-2">
          <Shield className="w-6 h-6 text-ai" />
          Forecast Model Quality
        </h2>
        {isLoading ? (
          <Card className="p-4 animate-pulse">
            <div className="h-8 w-1/4 bg-ink rounded mb-4" />
            <div className="h-64 bg-ink rounded" />
          </Card>
        ) : data ? (
          <div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <Card className="p-4">
                <p className="text-xs font-medium text-muted uppercase tracking-wide">Aggregate Model WAPE</p>
                <p className="text-3xl font-bold text-txt mt-1">{data.aggregate_model_wape !== null ? (data.aggregate_model_wape * 100).toFixed(2) + "%" : "N/A"}</p>
                <p className="text-xs text-muted mt-1">Weighted Absolute Percentage Error</p>
              </Card>
              <Card className="p-4">
                <p className="text-xs font-medium text-muted uppercase tracking-wide">Aggregate Naive WAPE</p>
                <p className="text-3xl font-bold text-txt mt-1">{data.aggregate_naive_wape !== null ? (data.aggregate_naive_wape * 100).toFixed(2) + "%" : "N/A"}</p>
                <p className="text-xs text-muted mt-1">Naive benchmark (last 7-day avg)</p>
              </Card>
              <Card className="p-4">
                <p className="text-xs font-medium text-muted uppercase tracking-wide">Eligible Series</p>
                <p className="text-3xl font-bold text-txt mt-1">{data.eligible_series_count}</p>
                <p className="text-xs text-muted mt-1">&gt;=28 days history, non-zero demand</p>
              </Card>
              <Card className="p-4">
                <p className="text-xs font-medium text-muted uppercase tracking-wide">Model Beats Naive</p>
                <p className="text-3xl font-bold text-risk-low mt-1">{data.model_wins_count} / {data.eligible_series_count}</p>
                <p className="text-xs text-muted mt-1">Lower WAPE than naive forecast</p>
              </Card>
            </div>

            <Card className="p-4">
              <h3 className="font-semibold text-txt mb-4">Per Series Backtest</h3>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="border-b border-hairline text-left text-xs font-semibold text-muted uppercase tracking-wider">
                      <th className="p-3">Facility</th>
                      <th className="p-3">Medicine</th>
                      <th className="p-3">Mean Demand</th>
                      <th className="p-3">Confidence</th>
                      <th className="p-3">Model WAPE</th>
                      <th className="p-3">Naive WAPE</th>
                      <th className="p-3">Beats Naive</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-hairline">
                    {data.series.map((s, i) => (
                      <tr key={i} className="hover:bg-raised/50">
                        <td className="p-3">{s.facility_code}</td>
                        <td className="p-3">{s.medicine_code}</td>
                        <td className="p-3">{s.mean_demand.toFixed(2)}/day</td>
                        <td className="p-3">
                          <Badge variant={s.confidence === "high" ? "success" : s.confidence === "medium" ? "info" : "warning"} className="text-[10px]">
                            {s.confidence}
                          </Badge>
                        </td>
                        <td className={`p-3 font-mono ${(s.model_wape <= s.naive_wape) ? "text-risk-low" : "text-risk-high"}`}>
                          {(s.model_wape * 100).toFixed(2)}%
                        </td>
                        <td className="p-3 font-mono text-muted">
                          {(s.naive_wape * 100).toFixed(2)}%
                        </td>
                        <td className="p-3">
                          <Badge variant={s.beats_naive ? "success" : "critical"} className="text-[10px]">
                            {s.beats_naive ? "Yes" : "No"}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        ) : (
          <Card className="p-4">
            <p className="text-muted">No model quality data available</p>
          </Card>
        )}
      </section>

      {/* Algorithmic Assumptions */}
      <section className="space-y-6" aria-labelledby="assumptions-heading">
        <h2 id="assumptions-heading" className="text-xl font-bold text-txt flex items-center gap-2">
          <Sparkles className="w-6 h-6 text-ai" />
          Algorithmic Assumptions
        </h2>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card className="p-4">
            <h3 className="font-semibold text-txt mb-4 flex items-center gap-2">
              <TrendingUp className="w-5 h-5 text-ai" />
              Demand Forecasting
            </h3>
            <ul className="space-y-2 text-sm text-muted">
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Damped Holt exponential smoothing with phi=0.9</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Weekday seasonality from last 56 days (if mean &gt;=5/day)</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Outlier capping via median + 3xMAD (1.4826 factor)</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Alpha/beta grid search (alpha 0.1-0.5, beta 0.05-0.2) minimizing SSE</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> 14-day rolling trend comparison for trend_pct</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Backtest at t-14 and t-7 vs naive 7-day average</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> P10/P50/P90 via sigma x (sqrt(t) - sqrt(t-1)) scaling</li>
            </ul>
          </Card>

          <Card className="p-4">
            <h3 className="font-semibold text-txt mb-4 flex items-center gap-2">
              <PackageSearch className="w-5 h-5 text-ai" />
              FEFO Projection &amp; Stockout
            </h3>
            <ul className="space-y-2 text-sm text-muted">
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Batches consumed in expiry order (earliest first, tie-break by batch_id)</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Expired batches removed at start of day (usable on expiry date)</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Committed transfers &amp; POs arrive as scheduled arrivals</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Stockout time = day + (opening_stock / demand) when unmet &gt; 0</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Stockout probability: normal CDF of (S - D) / (sigma*sqrt(L_eff))</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> L_eff = min(open PO ETAs) or preferred supplier lead + reliability buffer</li>
            </ul>
          </Card>

          <Card className="p-4">
            <h3 className="font-semibold text-txt mb-4 flex items-center gap-2">
              <AlertTriangle className="w-5 h-5 text-ai" />
              Risk Classification
            </h3>
            <ul className="space-y-2 text-sm text-muted">
              <li className="flex items-start gap-2"><Badge variant="critical" className="text-[10px] flex-shrink-0" /> CRITICAL: P50 &lt;=3d OR (P50 &lt; L_eff AND V-class AND P50 &lt;=7d)</li>
              <li className="flex items-start gap-2"><Badge variant="warning" className="text-[10px] flex-shrink-0" /> HIGH: P50 &lt;=7d OR P50 &lt; L_eff OR P90 &lt;=5d</li>
              <li className="flex items-start gap-2"><Badge variant="info" className="text-[10px] flex-shrink-0" /> MEDIUM: P50 &lt;=14d OR P90 &lt;=10d</li>
              <li className="flex items-start gap-2"><Badge variant="success" className="text-[10px] flex-shrink-0" /> LOW: Everything else</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Insufficient data caps risk at MEDIUM</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Risk score: 45% urgency + 25% prob + 20% criticality + 10% trend</li>
            </ul>
          </Card>

          <Card className="p-4">
            <h3 className="font-semibold text-txt mb-4 flex items-center gap-2">
              <RotateCcw className="w-5 h-5 text-ai" />
              Redistribution Engine
            </h3>
            <ul className="space-y-2 text-sm text-muted">
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Surplus = usable - (demand_window + safety_stock), floored to transfer_multiple</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Donors: risk must stay LOW, stockout prob &lt;=10% post-transfer</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Receivers: must strictly improve P50 stockout AND reduce stockout probability</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Batch shelf-life: (expiry - arrival) &gt;= min_shelf_life + 7d buffer</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Transport: road distance (1.35x crow), vehicle capacity, cold-chain match</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Edge score: 45% urgency + 25% expiry + 15% cost + 15% speed</li>
            </ul>
          </Card>

          <Card className="p-4">
            <h3 className="font-semibold text-txt mb-4 flex items-center gap-2">
              <ShoppingCart className="w-5 h-5 text-ai" />
              Procurement Logic
            </h3>
            <ul className="space-y-2 text-sm text-muted">
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> ROP = mu x L_eff + z x sigma x sqrt(L_eff) (VED-specific z)</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Order-up-to = mu x (L_eff + review + cycle) + safety_stock</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Trigger: IP &lt;= ROP OR projected_at_L &lt; safety_stock</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Supplier choice: cheapest with L_eff &lt;= P50, else fastest</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Emergency supplier: shorter lead, price premium applied</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Qty rounded to pack_multiple, min MOQ</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Capped by storage capacity &amp; consumable-before-expiry</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Wastage risk (any batch P50 waste &gt;0) blocks ordering</li>
            </ul>
          </Card>

          <Card className="p-4">
            <h3 className="font-semibold text-txt mb-4 flex items-center gap-2">
              <Database className="w-5 h-5 text-ai" />
              Data Integrity &amp; Simulation
            </h3>
            <ul className="space-y-2 text-sm text-muted">
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Inventory on-hand derived from batches.qty_on_hand (check &gt;=0)</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Every stock write increments settings.data_version (cache invalidation)</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> SQLite WAL mode, FK enforcement, timezone-aware timestamps</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Simulation runs on deep-copied snapshot (never mutates DB)</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> AI: template fallback + Gemini with strict numeric/date/ID validation</li>
              <li className="flex items-start gap-2"><Sparkles className="w-4 h-4 flex-shrink-0 mt-0.5 text-ai" /> Deterministic seed (PCG64(42)) for reproducible demo data</li>
            </ul>
          </Card>
        </div>
      </section>

      {/* Key Formulas Reference */}
      <section className="space-y-6" aria-labelledby="formulas-heading">
        <h2 id="formulas-heading" className="text-xl font-bold text-txt flex items-center gap-2">
          <FlaskConical className="w-6 h-6 text-ai" />
          Key Formulas Reference
        </h2>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <FormulaCard title="Safety Stock" formula="SS = z_VED x sigma x sqrt(L_eff)" description="VED-specific service level z-score times demand sigma times square root of effective lead time" />
          <FormulaCard title="Reorder Point" formula="ROP = mu x L_eff + SS" description="Mean daily demand times effective lead time plus safety stock" />
          <FormulaCard title="Order-Up-To" formula="OUT = mu x (L_eff + review + cycle) + SS" description="Demand over lead time plus review period plus procurement cycle plus safety stock" />
          <FormulaCard title="Stockout Probability" formula="P = 1 - Phi((S - D) / (sigma*sqrt(L_eff)))" description="Normal CDF of (available stock - demand) over demand uncertainty during lead time" />
          <FormulaCard title="Surplus" formula="Surplus = max(0, usable - (demand_window + SS))" description="Usable stock minus retention target (demand window + safety stock), floored to transfer multiple" />
          <FormulaCard title="Edge Score" formula="0.45xU + 0.25xE + 0.15xC + 0.15xS" description="Weighted sum of urgency, expiry avoidance, cost efficiency, and speed" />
          <FormulaCard title="Risk Score" formula="100 x (0.45xU + 0.25xP + 0.20xC + 0.10xT)" description="Urgency, stockout probability, VED criticality, and trend weighted sum" />
          <FormulaCard title="Demand Window" formula="Sum mu_daily[1..ceil(L_eff + review)]" description="Sum of forecasted daily demand over lead time plus review period" />
        </div>
      </section>
    </div>
  );
}

function FormulaCard({ title, formula, description }: { title: string; formula: string; description: string }) {
  return (
    <Card className="p-4">
      <h4 className="font-medium text-txt mb-2">{title}</h4>
      <code className="block bg-ink border border-hairline rounded p-3 font-mono text-ai text-sm overflow-x-auto mb-2">{formula}</code>
      <p className="text-xs text-muted">{description}</p>
    </Card>
  );
}

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`bg-surface border border-hairline rounded-xl ${className}`}>{children}</div>;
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