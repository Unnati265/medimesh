import React, { useState } from "react";
import { ChevronDown, ChevronRight, ShieldCheck, Sparkles } from "lucide-react";
import type { AIResponse } from "../../api/types";

export const AiBriefPanel: React.FC<{
  data: AIResponse;
  title?: string;
}> = ({ data, title = "AI explanation of verified data" }) => {
  const [showEvidence, setShowEvidence] = useState(false);

  return (
    <div className="rounded-xl border border-ai/40 bg-ai/5 p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4 text-ai" />
          <span className="text-xs font-semibold uppercase tracking-wider text-ai">{title}</span>
        </div>
        <div className="flex items-center gap-2 text-[11px]">
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-ai/15 border border-ai/35 text-ai">
            <ShieldCheck className="w-3 h-3" />
            {data.mode === "llm" ? "AI-written from verified data" : "Deterministic explanation"}
          </span>
        </div>
      </div>

      <p className="text-sm text-txt leading-relaxed">{data.summary}</p>

      {data.why.length > 0 && (
        <div>
          <div className="text-xs font-medium text-muted mb-1">Key Verified Drivers</div>
          <ul className="space-y-1 text-xs text-txt/90 list-disc pl-4">
            {data.why.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {data.recommended_actions.length > 0 && (
        <div>
          <div className="text-xs font-medium text-muted mb-1">Recommended Actions</div>
          <ul className="space-y-1 text-xs text-risk-low list-disc pl-4">
            {data.recommended_actions.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
        </div>
      )}

      {data.caveats.length > 0 && (
        <div className="text-[11px] text-muted italic">
          {data.caveats.join(" ")}
        </div>
      )}

      {/* Evidence Accordion */}
      <div className="pt-1 border-t border-ai/20">
        <button
          type="button"
          onClick={() => setShowEvidence((v) => !v)}
          className="inline-flex items-center gap-1.5 text-xs text-ai hover:underline py-1"
        >
          {showEvidence ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
          <span>Evidence FactPack ({data.fact_pack.length} verified facts)</span>
        </button>
        {showEvidence && (
          <div className="mt-2 space-y-1.5 max-h-56 overflow-y-auto pr-1">
            {data.fact_pack.map((f) => (
              <div
                key={f.id}
                className={`rounded border px-2.5 py-1.5 text-[11px] ${
                  data.cited_fact_ids.includes(f.id)
                    ? "border-ai/40 bg-surface/90"
                    : "border-hairline bg-surface/50"
                }`}
              >
                <div className="flex items-center gap-2">
                  <span className="font-mono text-ai font-semibold">{f.id}</span>
                  <span className="font-medium text-txt">{f.label}</span>
                  <span className="ml-auto text-[10px] uppercase text-muted">{f.category}</span>
                </div>
                <div className="mt-0.5 text-muted">{f.value}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
