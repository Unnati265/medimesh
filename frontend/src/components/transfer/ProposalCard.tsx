import React from "react";
import { ArrowRight, CheckCircle2, Sparkles, Truck, XCircle } from "lucide-react";
import type { RedistributionProposal } from "../../api/types";
import { cleanSimName, formatDays, formatINR, formatPct } from "../../lib/format";
import { ColdChainTag, Panel, RiskBadge } from "../ui/Primitives";

interface ProposalCardProps {
  proposal: RedistributionProposal;
  onApproveCreate?: (proposal: RedistributionProposal) => void;
  onExplain?: (proposal: RedistributionProposal) => void;
  actionLabel?: string;
  actionDisabled?: boolean;
}

export const ProposalCard: React.FC<ProposalCardProps> = ({
  proposal,
  onApproveCreate,
  onExplain,
  actionLabel = "Commit Transfer",
  actionDisabled = false,
}) => {
  return (
    <Panel className="p-4 flex flex-col gap-3.5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-sm font-semibold text-txt">{cleanSimName(proposal.medicine_name)}</span>
            {proposal.cold_chain_required && <ColdChainTag />}
            {proposal.is_expiry_driven && (
              <span className="px-2 py-0.5 rounded bg-risk-overstock/15 border border-risk-overstock/40 text-risk-overstock text-[11px] font-medium">
                Expiry-driven
              </span>
            )}
          </div>
          <div className="mt-1 flex items-center gap-2 text-xs text-muted flex-wrap">
            <span className="font-semibold text-txt">
              {proposal.donor_code} ({cleanSimName(proposal.donor_name)})
            </span>
            <ArrowRight className="w-3.5 h-3.5 text-risk-low" />
            <span className="font-semibold text-txt">
              {proposal.receiver_code} ({cleanSimName(proposal.receiver_name)})
            </span>
          </div>
        </div>
        <div className="text-right">
          <div className="text-xl font-semibold tabular-nums text-risk-low">
            {proposal.qty} <span className="text-xs font-normal text-muted">{proposal.unit_label}s</span>
          </div>
          <div className="text-[11px] text-muted tabular-nums">
            Score {(proposal.edge_score * 100).toFixed(0)} · Key <span className="font-mono">{proposal.proposal_key.slice(0, 8)}</span>
          </div>
        </div>
      </div>

      {/* Batches & Logistics */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 text-xs bg-raised/60 rounded-lg p-3 border border-hairline/60">
        <div>
          <div className="text-muted">Source FEFO Batches</div>
          <div className="mt-0.5 font-mono text-txt">
            {proposal.batches.map((b) => `${b.batch_no} (${b.qty})`).join(", ")}
          </div>
        </div>
        <div>
          <div className="text-muted">Transport & ETA</div>
          <div className="mt-0.5 flex items-center gap-1.5 text-txt">
            <Truck className="w-3.5 h-3.5 text-muted shrink-0" />
            <span className="tabular-nums">
              {cleanSimName(proposal.vehicle_name)} · {proposal.distance_km.toFixed(1)} km · ETA {(proposal.eta_days * 24).toFixed(1)}h ({proposal.eta_days.toFixed(2)}d)
            </span>
          </div>
        </div>
        <div>
          <div className="text-muted">Transport Cost / Waste Avoided</div>
          <div className="mt-0.5 tabular-nums text-txt">
            {formatINR(proposal.transport_cost)} ·{" "}
            <span className="text-risk-low">
              {proposal.wastage_avoided_units > 0
                ? `${proposal.wastage_avoided_units.toFixed(0)}u (${formatINR(proposal.wastage_avoided_value)}) saved`
                : "No donor waste"}
            </span>
          </div>
        </div>
      </div>

      {/* Verified Before / After Impact */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-lg border border-hairline/70 bg-ink/50 p-2.5">
          <div className="text-muted mb-1">Receiver Verified Re-Simulation</div>
          <div className="flex items-center gap-2 flex-wrap">
            <RiskBadge risk={proposal.receiver_before_risk} />
            <ArrowRight className="w-3.5 h-3.5 text-muted" />
            <RiskBadge risk={proposal.receiver_after_risk} />
          </div>
          <div className="mt-1.5 tabular-nums text-muted">
            Runway: <span className="text-txt">{formatDays(proposal.receiver_before_p50)}</span> →{" "}
            <span className="text-risk-low font-medium">{formatDays(proposal.receiver_after_p50)}</span> · Prob:{" "}
            {formatPct(proposal.receiver_before_prob)} → {formatPct(proposal.receiver_after_prob)}
          </div>
        </div>
        <div className="rounded-lg border border-hairline/70 bg-ink/50 p-2.5">
          <div className="text-muted mb-1">Donor Safety Post-Transfer</div>
          <div className="flex items-center gap-2">
            <RiskBadge risk={proposal.donor_before_risk} />
            <ArrowRight className="w-3.5 h-3.5 text-muted" />
            <RiskBadge risk={proposal.donor_after_risk} />
          </div>
          <div className="mt-1.5 tabular-nums text-muted">
            Donor P(stockout in lead): <span className="text-txt">{formatPct(proposal.donor_after_prob)}</span> (≤ 10% cap)
          </div>
        </div>
      </div>

      {/* Constraint Checklist */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-1.5 text-[11px]">
        {proposal.constraints.map((c) => (
          <div
            key={c.name}
            className={`flex items-start gap-1.5 rounded px-2 py-1.5 border ${
              c.passed
                ? "bg-risk-low/5 border-risk-low/25 text-txt"
                : "bg-risk-critical/10 border-risk-critical/35 text-risk-critical"
            }`}
            title={c.detail}
          >
            {c.passed ? (
              <CheckCircle2 className="w-3.5 h-3.5 text-risk-low shrink-0 mt-0.5" />
            ) : (
              <XCircle className="w-3.5 h-3.5 text-risk-critical shrink-0 mt-0.5" />
            )}
            <div className="min-w-0">
              <div className="font-medium truncate">{c.name}</div>
              <div className="text-muted tabular-nums truncate">{c.measured}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Actions */}
      {(onApproveCreate || onExplain) && (
        <div className="flex flex-wrap items-center justify-end gap-2 pt-1 border-t border-hairline/60">
          {onExplain && (
            <button
              type="button"
              onClick={() => onExplain(proposal)}
              className="inline-flex items-center gap-1.5 px-3 py-2 min-h-[44px] rounded-lg border border-ai/40 bg-ai/10 text-ai hover:bg-ai/20 text-xs font-medium"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Explain</span>
            </button>
          )}
          {onApproveCreate && (
            <button
              type="button"
              disabled={actionDisabled}
              onClick={() => onApproveCreate(proposal)}
              className="inline-flex items-center gap-1.5 px-4 py-2 min-h-[44px] rounded-lg bg-risk-low text-ink hover:opacity-90 text-xs font-semibold disabled:opacity-50"
            >
              <span>{actionLabel}</span>
            </button>
          )}
        </div>
      )}
    </Panel>
  );
};
