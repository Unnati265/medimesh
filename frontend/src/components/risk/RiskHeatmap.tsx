import React from "react";
import { useNavigate } from "react-router-dom";
import type { HeatmapResponse } from "../../api/types";
import { cleanSimName } from "../../lib/format";
import { RISK_COLORS, type RiskClass } from "../../lib/risk";

export const RiskHeatmap: React.FC<{ data: HeatmapResponse }> = ({ data }) => {
  const navigate = useNavigate();
  const cellMap = new Map<string, HeatmapResponse["cells"][0]>();
  for (const c of data.cells) {
    cellMap.set(`${c.facility_id}:${c.medicine_id}`, c);
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-xs">
        <thead>
          <tr>
            <th className="sticky left-0 z-10 bg-surface text-left py-2 px-2.5 border-b border-hairline text-muted font-medium min-w-[140px]">
              Medicine
            </th>
            {data.facilities.map((f) => (
              <th
                key={f.id}
                className="py-2 px-2 border-b border-hairline text-center text-muted font-medium whitespace-nowrap"
                title={cleanSimName(f.name)}
              >
                <div className="text-txt font-semibold">{f.code}</div>
                <div className="text-[10px] text-muted">{f.tier}</div>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {data.medicines.map((m) => (
            <tr key={m.id} className="hover:bg-raised/40">
              <td className="sticky left-0 z-10 bg-surface/95 py-1.5 px-2.5 border-b border-hairline/60 font-medium text-txt whitespace-nowrap">
                <div className="flex items-center gap-1.5">
                  <span className="inline-block w-4 text-center rounded bg-raised text-[10px] font-mono text-muted">
                    {m.ved_class}
                  </span>
                  <span className="truncate max-w-[165px]" title={cleanSimName(m.name)}>
                    {cleanSimName(m.name)}
                  </span>
                </div>
              </td>
              {data.facilities.map((f) => {
                const cell = cellMap.get(`${f.id}:${m.id}`);
                if (!cell) return <td key={f.id} className="border-b border-hairline/60 p-1" />;
                const cls = RISK_COLORS[(cell.risk_class in RISK_COLORS ? cell.risk_class : "LOW") as RiskClass];
                return (
                  <td key={f.id} className="border-b border-hairline/60 p-1 text-center">
                    <button
                      type="button"
                      onClick={() => navigate(`/inventory/${f.id}/${m.id}`)}
                      className={`w-full min-h-[34px] px-1.5 py-1 rounded border text-[11px] font-mono tabular-nums transition hover:scale-[1.03] focus:outline-none focus:ring-2 focus:ring-ai ${cls.bg} ${cls.text} ${cls.border}`}
                      title={`${cleanSimName(f.name)} × ${cleanSimName(m.name)}: ${cell.risk_class} (${cell.p50_stockout_days !== null ? `${cell.p50_stockout_days.toFixed(1)}d` : ">60d"}, usable ${cell.usable_stock})`}
                    >
                      {cell.p50_stockout_days !== null ? `${cell.p50_stockout_days.toFixed(1)}d` : ">60"}
                    </button>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
