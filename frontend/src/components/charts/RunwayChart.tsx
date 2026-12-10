import React from "react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ProjectionPoint } from "../../api/types";

interface RunwayChartProps {
  baseline: ProjectionPoint[];
  after?: ProjectionPoint[];
  leadTimeDays?: number;
  p50StockoutDays?: number | null;
  unitLabel?: string;
  expiryDays?: { day: number; label: string }[];
  afterLabel?: string;
  height?: number;
}

export const RunwayChart: React.FC<RunwayChartProps> = ({
  baseline,
  after,
  leadTimeDays,
  p50StockoutDays,
  unitLabel = "units",
  expiryDays = [],
  afterLabel = "Post-Transfer P50",
  height = 290,
}) => {
  const data = baseline.map((pt, idx) => {
    const aft = after?.[idx];
    return {
      day: pt.day,
      date: pt.date,
      p10: pt.p10_stock,
      bandRange: Math.max(0, pt.p90_stock - pt.p10_stock),
      p50: pt.p50_stock,
      p90: pt.p90_stock,
      afterP50: aft ? aft.p50_stock : undefined,
      expired: pt.expired_qty,
      arrivals: pt.arrivals_qty,
    };
  });

  const leadDayInt = leadTimeDays ? Math.round(leadTimeDays) : undefined;
  const stockoutDayInt = p50StockoutDays !== null && p50StockoutDays !== undefined ? Math.ceil(p50StockoutDays) : undefined;

  return (
    <div style={{ height }} className="w-full">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 14, right: 16, left: 0, bottom: 4 }}>
          <CartesianGrid stroke="#26334f" strokeDasharray="3 3" opacity={0.5} />
          <XAxis
            dataKey="day"
            stroke="#8da0c3"
            tick={{ fontSize: 11, fill: "#8da0c3" }}
            tickFormatter={(v) => `D${v}`}
          />
          <YAxis stroke="#8da0c3" tick={{ fontSize: 11, fill: "#8da0c3" }} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#111a2e",
              border: "1px solid #26334f",
              borderRadius: "8px",
              fontSize: "12px",
              color: "#e6ecf8",
            }}
            formatter={(val: number, name: string) => {
              if (name === "p10") return [`${val.toFixed(1)} ${unitLabel}`, "P90-demand Lower"];
              if (name === "bandRange") return null;
              return [`${val.toFixed(1)} ${unitLabel}`, name];
            }}
            labelFormatter={(day) => `Day ${day}`}
          />
          {/* P10-P90 confidence band built with stacked Area: base p10 transparent + bandRange */}
          <Area type="monotone" dataKey="p10" stackId="band" stroke="none" fill="transparent" isAnimationActive={false} />
          <Area
            type="monotone"
            dataKey="bandRange"
            stackId="band"
            stroke="none"
            fill="#7C9BFF"
            fillOpacity={0.16}
            name="P10–P90 Band"
            isAnimationActive={false}
          />
          <Line
            type="monotone"
            dataKey="p50"
            name="Baseline P50"
            stroke="#FF9F43"
            strokeWidth={2.5}
            dot={false}
            isAnimationActive={false}
          />
          {after && after.length > 0 && (
            <Line
              type="monotone"
              dataKey="afterP50"
              name={afterLabel}
              stroke="#2DD4BF"
              strokeWidth={2.5}
              strokeDasharray="5 3"
              dot={false}
              isAnimationActive={false}
            />
          )}
          {leadDayInt && leadDayInt <= 60 && (
            <ReferenceLine
              x={leadDayInt}
              stroke="#8B7CFF"
              strokeDasharray="4 4"
              label={{ value: `Lead ${leadTimeDays?.toFixed(0)}d`, position: "top", fill: "#8B7CFF", fontSize: 11 }}
            />
          )}
          {stockoutDayInt && stockoutDayInt <= 60 && (
            <ReferenceLine
              x={stockoutDayInt}
              stroke="#FF5D73"
              strokeWidth={1.5}
              label={{ value: `Stockout ${p50StockoutDays?.toFixed(1)}d`, position: "insideTopRight", fill: "#FF5D73", fontSize: 11 }}
            />
          )}
          {expiryDays
            .filter((e) => e.day >= 1 && e.day <= 60)
            .slice(0, 3)
            .map((e, i) => (
              <ReferenceLine
                key={i}
                x={e.day}
                stroke="#F5B942"
                strokeDasharray="2 3"
                label={{ value: e.label, position: "insideBottomRight", fill: "#F5B942", fontSize: 10 }}
              />
            ))}
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
};
