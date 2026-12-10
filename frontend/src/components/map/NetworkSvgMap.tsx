import React from "react";
import type { NetworkEdge, NetworkNode } from "../../api/types";
import { cleanSimName } from "../../lib/format";
import { RISK_COLORS, type RiskClass } from "../../lib/risk";

interface NetworkSvgMapProps {
  nodes: NetworkNode[];
  edges: NetworkEdge[];
  selectedNodeId?: number | null;
  onSelectNode?: (node: NetworkNode) => void;
  compact?: boolean;
}

export const NetworkSvgMap: React.FC<NetworkSvgMapProps> = ({
  nodes,
  edges,
  selectedNodeId,
  onSelectNode,
  compact = false,
}) => {
  if (!nodes.length) {
    return (
      <div className="h-64 flex items-center justify-center text-xs text-muted">
        No network nodes available
      </div>
    );
  }

  const width = 680;
  const height = compact ? 280 : 380;
  const padX = 80;
  const padY = 55;

  const lats = nodes.map((n) => n.latitude);
  const lons = nodes.map((n) => n.longitude);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLon = Math.min(...lons);
  const maxLon = Math.max(...lons);

  const project = (lat: number, lon: number) => {
    const lonSpan = Math.max(0.05, maxLon - minLon);
    const latSpan = Math.max(0.05, maxLat - minLat);
    const x = padX + ((lon - minLon) / lonSpan) * (width - 2 * padX);
    // North up: higher lat -> smaller y
    const y = padY + ((maxLat - lat) / latSpan) * (height - 2 * padY);
    return { x, y };
  };

  const posMap = new Map<number, { x: number; y: number }>();
  nodes.forEach((n) => posMap.set(n.id, project(n.latitude, n.longitude)));

  const radiusForTier = (tier: string) => {
    if (tier === "DH") return 20;
    if (tier === "TH") return 16;
    if (tier === "CHC") return 13;
    return 11;
  };

  return (
    <div className="w-full overflow-hidden rounded-lg bg-ink/70 border border-hairline">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto block"
        role="img"
        aria-label="Mysuru district medicine supply network schematic"
      >
        <defs>
          <marker id="arrow-proposed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#7C9BFF" />
          </marker>
          <marker id="arrow-committed" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#2DD4BF" />
          </marker>
        </defs>

        {/* Subtle lat/lon reference grid */}
        {[0.25, 0.5, 0.75].map((f) => (
          <g key={f} opacity={0.18}>
            <line x1={0} y1={height * f} x2={width} y2={height * f} stroke="#8da0c3" strokeDasharray="3 6" />
            <line x1={width * f} y1={0} x2={width * f} y2={height} stroke="#8da0c3" strokeDasharray="3 6" />
          </g>
        ))}

        {/* Transfer Arcs */}
        {edges.map((edge, idx) => {
          const from = posMap.get(edge.donor_facility_id);
          const to = posMap.get(edge.receiver_facility_id);
          if (!from || !to) return null;

          const mx = (from.x + to.x) / 2;
          const my = (from.y + to.y) / 2;
          const dx = to.x - from.x;
          const dy = to.y - from.y;
          const offset = (idx % 2 === 0 ? 1 : -1) * 28;
          const cx = mx - dy * 0.14 + (Math.abs(dy) < 20 ? 0 : offset * 0.3);
          const cy = my + dx * 0.14 - 22;

          const isCommitted = edge.edge_type === "committed";
          const strokeColor = edge.cold_chain ? "#38BDF8" : isCommitted ? "#2DD4BF" : "#7C9BFF";

          return (
            <g key={edge.id}>
              <path
                d={`M ${from.x} ${from.y} Q ${cx} ${cy} ${to.x} ${to.y}`}
                fill="none"
                stroke={strokeColor}
                strokeWidth={isCommitted ? 2.6 : 2}
                strokeDasharray={isCommitted ? undefined : "6 5"}
                className={isCommitted ? undefined : "animate-dash-flow"}
                markerEnd={isCommitted ? "url(#arrow-committed)" : "url(#arrow-proposed)"}
                opacity={0.9}
              >
                <title>
                  {`${cleanSimName(edge.medicine_name)}: ${edge.qty} units (${edge.status}, ETA ${(edge.eta_days * 24).toFixed(1)}h)`}
                </title>
              </path>
              {!compact && (
                <text
                  x={(from.x + 2 * cx + to.x) / 4}
                  y={(from.y + 2 * cy + to.y) / 4 - 4}
                  textAnchor="middle"
                  fill={strokeColor}
                  fontSize="10"
                  fontFamily="IBM Plex Mono, monospace"
                >
                  {edge.qty}u {edge.cold_chain ? "❄" : ""}
                </text>
              )}
            </g>
          );
        })}

        {/* Facility Nodes */}
        {nodes.map((node) => {
          const p = posMap.get(node.id)!;
          const r = radiusForTier(node.tier);
          const riskCfg = RISK_COLORS[(node.worst_risk in RISK_COLORS ? node.worst_risk : "LOW") as RiskClass];
          const isSelected = selectedNodeId === node.id;

          return (
            <g
              key={node.id}
              transform={`translate(${p.x}, ${p.y})`}
              onClick={() => onSelectNode?.(node)}
              className={onSelectNode ? "cursor-pointer" : undefined}
            >
              {node.worst_risk === "CRITICAL" && (
                <circle r={r + 7} fill={riskCfg.hex} opacity={0.18} />
              )}
              <circle
                r={r}
                fill="#111a2e"
                stroke={isSelected ? "#E6ECF8" : riskCfg.hex}
                strokeWidth={isSelected ? 3 : 2.2}
              />
              <circle r={r - 5} fill={riskCfg.hex} opacity={0.25} />
              <text
                y={3}
                textAnchor="middle"
                fill="#E6ECF8"
                fontSize="10"
                fontWeight="600"
                fontFamily="IBM Plex Mono, monospace"
              >
                {node.code}
              </text>
              <text
                y={r + 14}
                textAnchor="middle"
                fill="#E6ECF8"
                fontSize="10.5"
                fontWeight="500"
              >
                {cleanSimName(node.name).replace(" Community Health Centre", " CHC").replace(" District Hospital", " DH").replace(" Taluk Hospital", " TH")}
              </text>
              {!compact && (
                <text
                  y={r + 26}
                  textAnchor="middle"
                  fill="#8da0c3"
                  fontSize="9.5"
                  fontFamily="IBM Plex Mono, monospace"
                >
                  {node.tier} · {node.worst_risk} {node.cold_chain_capable ? "· CC" : ""}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <div className="px-3 py-2 border-t border-hairline flex flex-wrap items-center gap-4 text-[11px] text-muted">
        <span className="inline-flex items-center gap-1.5">
          <span className="w-4 border-t-2 border-dashed border-ai" /> Proposed Transfer
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-4 border-t-2 border-risk-low" /> Committed Transfer
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="w-4 border-t-2 border-sky-400" /> Cold-Chain Route
        </span>
        <span className="ml-auto">Offline SVG schematic (Mysuru district coordinates)</span>
      </div>
    </div>
  );
};
