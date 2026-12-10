import React, { useEffect, useState } from "react";
import { AlertTriangle, TrendingUp, PackageSearch, Truck, ShoppingCart, RotateCcw, ExternalLink, Sparkles, ChevronRight } from "lucide-react";
import { useSummary, useHeatmap } from "../api/hooks";
import { RiskHeatmap } from "../components/risk/RiskHeatmap";
import { CoverRibbon } from "../components/risk/CoverRibbon";
import { NetworkSvgMap } from "../components/map/NetworkSvgMap";
import { AiDrawer } from "../components/ai/AiDrawer";
import { formatNumber, formatCurrency, cleanSimName } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";

export default function CommandCenter() {
  const { data: summary, isLoading: summaryLoading } = useSummary();
  const { data: heatmap, isLoading: heatmapLoading } = useHeatmap();
  const [aiOpen, setAiOpen] = useState(false);
  const [aiPrompt, setAiPrompt] = useState("");

  const handleAiPrompt = (prompt: string) => {
    setAiPrompt(prompt);
    setAiOpen(true);
  };

  if (summaryLoading) {
    return (
      <div className="space-y-6" role="status" aria-label="Loading dashboard">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="p-4 rounded-xl bg-surface border border-hairline animate-pulse">
              <div className="h-4 w-1/4 bg-raised rounded mb-2" />
              <div className="h-8 w-1/2 bg-raised rounded" />
            </div>
          ))}
        </div>
        <div className="h-80 bg-surface border border-hairline rounded-xl animate-pulse" />
      </div>
    );
  }

  const kpis = summary?.kpis || ({} as { critical_count: number; high_count: number; pairs_at_risk: number; wastage_at_risk_value_before: number; wastage_at_risk_value_after: number; proposals_count: number; unmatched_shortages_count: number; service_level_before_pct: number; service_level_after_pct: number; surplus_redistributable_value: number; procurement_cost_avoided: number });

  const criticalCount = kpis.critical_count ?? 0;
  const highCount = kpis.high_count ?? 0;
  const pairsAtRisk = kpis.pairs_at_risk ?? 0;
  const wastageBefore = kpis.wastage_at_risk_value_before ?? 0;
  const wastageAfter = kpis.wastage_at_risk_value_after ?? 0;
  const proposalsCount = kpis.proposals_count ?? 0;
  const unmatchedCount = kpis.unmatched_shortages_count ?? 0;
  const serviceBefore = kpis.service_level_before_pct ?? 0;
  const serviceAfter = kpis.service_level_after_pct ?? 0;
  const procurementAvoided = kpis.procurement_cost_avoided ?? 0;

  const topRisks = summary?.top_risks ?? [];
  const actions = summary?.actions_today ?? [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-txt">Command Center</h1>
          <p className="text-muted text-sm">
            Network overview as of {summary?.as_of_date ? new Date(summary.as_of_date).toLocaleDateString() : "—"}
            <span className="mx-2">·</span>
            Data v{summary?.data_version ?? "—"}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => handleAiPrompt("Give me a network health summary")}
            className="inline-flex items-center gap-2 px-3 py-2 rounded-lg bg-ai/10 text-ai text-sm font-medium border border-ai/30 hover:bg-ai/20 transition-colors min-h-[44px]"
          >
            <Sparkles className="w-4 h-4" />
            Ask AI
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <KpiCard
          title="Critical Risks"
          value={criticalCount}
          icon={AlertTriangle}
          iconColor="risk-critical"
          trend={criticalCount > 0 ? "Needs attention" : "All clear"}
          trendColor="risk-critical"
        />
        <KpiCard
          title="High Risks"
          value={highCount}
          icon={AlertTriangle}
          iconColor="risk-high"
          trend={`${pairsAtRisk} pairs at risk`}
          trendColor="risk-high"
        />
        <KpiCard
          title="Wastage at Risk"
          value={formatCurrency(wastageBefore)}
          icon={PackageSearch}
          iconColor="risk-medium"
          trend={`After redistribution: ${formatCurrency(wastageAfter)}`}
          trendColor={wastageAfter < wastageBefore ? "risk-low" : "risk-high"}
        />
        <KpiCard
          title="Service Level"
          value={`${serviceAfter.toFixed(1)}%`}
          icon={TrendingUp}
          iconColor="risk-low"
          trend={`Before: ${serviceBefore.toFixed(1)}%`}
          trendColor="risk-low"
        />
        <KpiCard
          title="Procurement Avoided"
          value={formatCurrency(procurementAvoided)}
          icon={ShoppingCart}
          iconColor="ai"
          trend={`${proposalsCount} transfers • ${unmatchedCount} unmatched`}
          trendColor="muted"
        />
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Column - Heatmap + Map */}
        <div className="lg:col-span-7 space-y-6">
          {/* Risk Heatmap */}
          <section className="bg-surface border border-hairline rounded-xl overflow-hidden" aria-labelledby="heatmap-heading">
            <div className="px-4 py-3 border-b border-hairline flex items-center justify-between">
              <h2 id="heatmap-heading" className="font-semibold text-txt flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-risk-high" />
                Network Risk Heatmap
              </h2>
              <span className="text-xs text-muted">Click cell for details</span>
            </div>
            <div className="p-4">
              {heatmap ? (
                <RiskHeatmap data={heatmap} />
              ) : (
                <div className="h-64 flex items-center justify-center text-muted">
                  {heatmapLoading ? "Loading heatmap…" : "Unable to load heatmap"}
                </div>
              )}
            </div>
          </section>

          {/* Network Map */}
          <section className="bg-surface border border-hairline rounded-xl overflow-hidden" aria-labelledby="map-heading">
            <div className="px-4 py-3 border-b border-hairline flex items-center justify-between">
              <h2 id="map-heading" className="font-semibold text-txt flex items-center gap-2">
                <Truck className="w-5 h-5 text-ai" />
                Mysuru District Network
              </h2>
              <span className="text-xs text-muted">Dashed = proposed • Solid = committed</span>
            </div>
            <div className="p-4">
              {summary && (
                <NetworkSvgMap
                  nodes={[
                    ...summary.kpis.total_pairs > 0
                      ? [
                          {
                            id: 1,
                            code: "F-A",
                            name: "Hunsur CHC",
                            tier: "CHC",
                            latitude: 12.30,
                            longitude: 76.29,
                            cold_chain_capable: true,
                            worst_risk: "CRITICAL" as RiskClass,
                            critical_count: 1,
                            high_count: 0,
                            wastage_value: 0,
                          },
                          {
                            id: 2,
                            code: "F-B",
                            name: "Mysuru DH",
                            tier: "DH",
                            latitude: 12.31,
                            longitude: 76.65,
                            cold_chain_capable: true,
                            worst_risk: "HIGH" as RiskClass,
                            critical_count: 0,
                            high_count: 1,
                            wastage_value: 0,
                          },
                          {
                            id: 3,
                            code: "F-C",
                            name: "Nanjangud TH",
                            tier: "TH",
                            latitude: 12.12,
                            longitude: 76.68,
                            cold_chain_capable: true,
                            worst_risk: "MEDIUM" as RiskClass,
                            critical_count: 0,
                            high_count: 0,
                            wastage_value: 0,
                          },
                          {
                            id: 4,
                            code: "F-D",
                            name: "T. Narasipura PHC",
                            tier: "PHC",
                            latitude: 12.21,
                            longitude: 76.90,
                            cold_chain_capable: false,
                            worst_risk: "HIGH" as RiskClass,
                            critical_count: 0,
                            high_count: 1,
                            wastage_value: 0,
                          },
                          {
                            id: 5,
                            code: "F-E",
                            name: "H.D. Kote CHC",
                            tier: "CHC",
                            latitude: 12.10,
                            longitude: 76.33,
                            cold_chain_capable: true,
                            worst_risk: "MEDIUM" as RiskClass,
                            critical_count: 0,
                            high_count: 0,
                            wastage_value: 0,
                          },
                          {
                            id: 6,
                            code: "F-F",
                            name: "Periyapatna PHC",
                            tier: "PHC",
                            latitude: 12.34,
                            longitude: 76.10,
                            cold_chain_capable: false,
                            worst_risk: "CRITICAL" as RiskClass,
                            critical_count: 1,
                            high_count: 0,
                            wastage_value: 0,
                          },
                        ]
                      : [],
                  ]}
                  edges={summary?.actions_today
                    ?.filter((a) => a.action_type === "transfer")
                    .map((a) => ({
                      id: a.ref_key || `action-${a.facility_id}-${a.medicine_id}`,
                      edge_type: "proposed" as const,
                      status: "proposed",
                      donor_facility_id: 2,
                      receiver_facility_id: a.facility_id,
                      medicine_id: a.medicine_id,
                      medicine_name: a.title,
                      qty: parseInt(a.title.match(/\d+/)?.[0] || "0"),
                      eta_days: 0.5,
                      cold_chain: false,
                    })) || []
                  }
                  compact
                />
              )}
            </div>
          </section>
        </div>

        {/* Right Column - Top Risks + Actions */}
        <div className="lg:col-span-5 space-y-6">
          {/* Top Risks */}
          <section className="bg-surface border border-hairline rounded-xl overflow-hidden" aria-labelledby="top-risks-heading">
            <div className="px-4 py-3 border-b border-hairline flex items-center justify-between">
              <h2 id="top-risks-heading" className="font-semibold text-txt flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-risk-high" />
                Top Risks
              </h2>
              <a
                href="/stockout"
                className="text-xs text-ai hover:underline flex items-center gap-1"
              >
                View all <ChevronRight className="w-3 h-3" />
              </a>
            </div>
            <div className="divide-y divide-hairline">
              {topRisks.length > 0 ? (
                topRisks.map((risk, idx) => (
                  <TopRiskRow key={`${risk.facility_id}-${risk.medicine_id}`} risk={risk} index={idx} />
                ))
              ) : (
                <div className="p-6 text-center text-muted">No critical risks detected</div>
              )}
            </div>
          </section>

          {/* Actions Today */}
          <section className="bg-surface border border-hairline rounded-xl overflow-hidden" aria-labelledby="actions-heading">
            <div className="px-4 py-3 border-b border-hairline flex items-center justify-between">
              <h2 id="actions-heading" className="font-semibold text-txt flex items-center gap-2">
                <RotateCcw className="w-5 h-5 text-ai" />
                Actions Today
              </h2>
              <span className="text-xs text-muted">{actions.length} items</span>
            </div>
            <div className="divide-y divide-hairline">
              {actions.length > 0 ? (
                actions.slice(0, 8).map((action, idx) => (
                  <ActionRow key={idx} action={action} />
                ))
              ) : (
                <div className="p-6 text-center text-muted">No immediate actions required</div>
              )}
            </div>
          </section>

          {/* Quick AI Prompts */}
          <section className="bg-surface border border-hairline rounded-xl p-4" aria-labelledby="ai-prompts-heading">
            <h3 id="ai-prompts-heading" className="font-semibold text-txt mb-3 flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-ai" />
              Quick Questions
            </h3>
            <div className="flex flex-wrap gap-2">
              {[
                "Which facilities have the highest stockout risk?",
                "Show me all expiring batches across the network",
                "What transfers are recommended today?",
                "Why is Hunsur F-A at risk for Amoxicillin?",
                "Which shortages have no feasible donor?",
              ].map((prompt) => (
                <button
                  key={prompt}
                  onClick={() => handleAiPrompt(prompt)}
                  className="text-left text-xs px-3 py-2 rounded-lg border border-ai/35 bg-ai/10 text-ai hover:bg-ai/20 transition-colors"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </section>
        </div>
      </div>

      <AiDrawer open={aiOpen} onClose={() => setAiOpen(false)} initialPrompt={aiPrompt} />
    </div>
  );
}

function KpiCard({
  title,
  value,
  icon: Icon,
  iconColor,
  trend,
  trendColor,
}: {
  title: string;
  value: string | number;
  icon: React.ComponentType<{ className?: string }>;
  iconColor: string;
  trend: string;
  trendColor: string;
}) {
  return (
    <div className="bg-surface border border-hairline rounded-xl p-4">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-muted uppercase tracking-wide">{title}</p>
          <p className="text-2xl font-bold text-txt mt-1">{value}</p>
          <p className={`text-xs mt-1 ${trendColor === "muted" ? "text-muted" : `text-${trendColor}`}`}>{trend}</p>
        </div>
        <div className={`p-2 rounded-lg bg-${iconColor}/15 text-${iconColor}`}>
          <Icon className="w-6 h-6" aria-hidden="true" />
        </div>
      </div>
    </div>
  );
}

function TopRiskRow({ risk, index }: { risk: any; index: number }) {
  const riskCfg = RISK_COLORS[(risk.risk_class in RISK_COLORS ? risk.risk_class : "LOW") as RiskClass];
  const coverDays = risk.p50_stockout_days ?? risk.cover_days;

  return (
    <a
      href={`/inventory/${risk.facility_id}/${risk.medicine_id}`}
      className="block p-3 hover:bg-raised transition-colors"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span
              className={`px-2 py-0.5 rounded text-xs font-semibold ${riskCfg.bg} ${riskCfg.text}`}
            >
              {risk.risk_class}
            </span>
            <span className="text-xs text-muted">{risk.facility_code}</span>
            <span className="text-xs text-muted">•</span>
            <span className="text-xs font-medium text-txt truncate">{cleanSimName(risk.medicine_name)}</span>
            <span className="text-xs text-muted">({risk.ved_class})</span>
          </div>
          <div className="mt-1 flex items-center gap-3 text-xs text-muted">
            <span className="flex items-center gap-1">
              <PackageSearch className="w-3 h-3" />
              {risk.usable_stock} units
            </span>
            <span className="flex items-center gap-1">
              <TrendingUp className="w-3 h-3" />
              {risk.trend_pct >= 0 ? "+" : ""}{risk.trend_pct.toFixed(1)}%
            </span>
            {coverDays !== null && coverDays !== undefined && (
              <span className="flex items-center gap-1 text-risk-high">
                <AlertTriangle className="w-3 h-3" />
                {coverDays.toFixed(1)}d cover
              </span>
            )}
          </div>
        </div>
        <div className="flex flex-col items-end gap-1">
          <span className={`text-lg font-bold ${riskCfg.text}`}>{risk.risk_score.toFixed(1)}</span>
          <span className="text-xs text-muted">score</span>
        </div>
      </div>
    </a>
  );
}

function ActionRow({ action }: { action: any }) {
  const priorityColors: Record<string, { bg: string; text: string; border: string }> = {
    CRITICAL: { bg: "bg-risk-critical/10", text: "text-risk-critical", border: "border-risk-critical/30" },
    HIGH: { bg: "bg-risk-high/10", text: "text-risk-high", border: "border-risk-high/30" },
    MEDIUM: { bg: "bg-risk-medium/10", text: "text-risk-medium", border: "border-risk-medium/30" },
    LOW: { bg: "bg-risk-low/10", text: "text-risk-low", border: "border-risk-low/30" },
  };
  const colors = priorityColors[action.priority] || priorityColors.MEDIUM;
  const icons: Record<string, React.ComponentType<{ className?: string }>> = {
    transfer: Truck,
    order: ShoppingCart,
    expiry: AlertTriangle,
  };
  const Icon = icons[action.action_type] || AlertTriangle;

  return (
    <a
      href={action.link}
      className={`block p-3 hover:bg-raised transition-colors border-l-3 ${colors.border} ${colors.bg}`}
    >
      <div className="flex items-start gap-3">
        <div className={`p-1.5 rounded ${colors.bg} ${colors.text}`}>
          <Icon className="w-4 h-4" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="font-medium text-sm text-txt">{action.title}</p>
          <p className="text-xs text-muted mt-0.5">{action.subtitle}</p>
        </div>
        <span className={`px-2 py-0.5 rounded text-xs font-semibold ${colors.bg} ${colors.text}`}>
          {action.priority}
        </span>
      </div>
    </a>
  );
}

// Need to import Link
import { Link } from "react-router-dom";