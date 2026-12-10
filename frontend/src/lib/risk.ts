export type RiskClass = "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";

export const RISK_COLORS: Record<RiskClass, { text: string; bg: string; border: string; hex: string; label: string }> = {
  CRITICAL: {
    text: "text-risk-critical",
    bg: "bg-risk-critical/15",
    border: "border-risk-critical/40",
    hex: "#FF5D73",
    label: "Critical",
  },
  HIGH: {
    text: "text-risk-high",
    bg: "bg-risk-high/15",
    border: "border-risk-high/40",
    hex: "#FF9F43",
    label: "High",
  },
  MEDIUM: {
    text: "text-risk-medium",
    bg: "bg-risk-medium/15",
    border: "border-risk-medium/40",
    hex: "#F5B942",
    label: "Medium",
  },
  LOW: {
    text: "text-risk-low",
    bg: "bg-risk-low/15",
    border: "border-risk-low/40",
    hex: "#2DD4BF",
    label: "Low",
  },
};

export const EXPIRY_COLORS: Record<string, { text: string; bg: string; border: string; label: string }> = {
  EXPIRED: {
    text: "text-risk-critical",
    bg: "bg-risk-critical/15",
    border: "border-risk-critical/40",
    label: "Expired",
  },
  RED: {
    text: "text-risk-critical",
    bg: "bg-risk-critical/15",
    border: "border-risk-critical/40",
    label: "Expiry ≤30d",
  },
  AMBER: {
    text: "text-risk-high",
    bg: "bg-risk-high/15",
    border: "border-risk-high/40",
    label: "Expiry ≤90d",
  },
  WATCH: {
    text: "text-risk-medium",
    bg: "bg-risk-medium/15",
    border: "border-risk-medium/40",
    label: "Watch ≤30d",
  },
  GREEN: {
    text: "text-risk-low",
    bg: "bg-risk-low/15",
    border: "border-risk-low/40",
    label: "Safe",
  },
};

export function riskSeverityRank(risk: string): number {
  switch (risk) {
    case "CRITICAL":
      return 4;
    case "HIGH":
      return 3;
    case "MEDIUM":
      return 2;
    default:
      return 1;
  }
}
