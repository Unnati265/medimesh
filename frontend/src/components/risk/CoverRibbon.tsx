import React from "react";

export const CoverRibbon: React.FC<{
  coverDays: number | null;
  leadDays: number;
  maxScaleDays?: number;
}> = ({ coverDays, leadDays, maxScaleDays = 30 }) => {
  const effectiveCover = coverDays === null ? maxScaleDays : Math.min(maxScaleDays, coverDays);
  const coverPct = Math.max(2, Math.min(100, (effectiveCover / maxScaleDays) * 100));
  const leadPct = Math.max(2, Math.min(100, (leadDays / maxScaleDays) * 100));
  const isShort = coverDays !== null && coverDays < leadDays;

  return (
    <div className="w-full min-w-[110px]">
      <div className="relative h-2.5 rounded-full bg-ink border border-hairline overflow-visible">
        <div
          className={`h-full rounded-full transition-all ${
            isShort ? "bg-risk-critical" : coverDays !== null && coverDays <= 14 ? "bg-risk-medium" : "bg-risk-low"
          }`}
          style={{ width: `${coverPct}%` }}
        />
        <div
          className="absolute -top-1 bottom-[-4px] w-0.5 bg-txt/80"
          style={{ left: `${leadPct}%` }}
          title={`Resupply lead time: ${leadDays.toFixed(1)} d`}
        />
      </div>
      <div className="mt-1 flex justify-between text-[10px] text-muted tabular-nums">
        <span>{coverDays === null ? ">60d" : `${coverDays.toFixed(1)}d`}</span>
        <span>L:{leadDays.toFixed(0)}d</span>
      </div>
    </div>
  );
};
