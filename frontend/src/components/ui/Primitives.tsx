import React from "react";
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  Clock,
  RefreshCw,
  ShieldAlert,
  Snowflake,
  TrendingUp,
} from "lucide-react";
import { EXPIRY_COLORS, RISK_COLORS, type RiskClass } from "../../lib/risk";

export const RiskBadge: React.FC<{ risk: string; isOverstock?: boolean }> = ({ risk, isOverstock }) => {
  const key = (risk in RISK_COLORS ? risk : "LOW") as RiskClass;
  const style = RISK_COLORS[key];
  const Icon =
    key === "CRITICAL"
      ? AlertOctagon
      : key === "HIGH"
      ? AlertTriangle
      : key === "MEDIUM"
      ? Clock
      : CheckCircle2;

  return (
    <span className="inline-flex items-center gap-1.5 flex-wrap">
      <span
        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border text-xs font-medium tracking-wide uppercase ${style.bg} ${style.text} ${style.border}`}
      >
        <Icon className="w-3 h-3" aria-hidden="true" />
        <span>{style.label}</span>
      </span>
      {isOverstock && (
        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded border text-xs font-medium bg-risk-overstock/15 text-risk-overstock border-risk-overstock/40">
          <TrendingUp className="w-3 h-3" aria-hidden="true" />
          <span>Overstock</span>
        </span>
      )}
    </span>
  );
};

export const ExpiryBadge: React.FC<{ expiryClass: string }> = ({ expiryClass }) => {
  const cfg = EXPIRY_COLORS[expiryClass] || EXPIRY_COLORS.GREEN;
  const Icon =
    expiryClass === "EXPIRED" || expiryClass === "RED"
      ? ShieldAlert
      : expiryClass === "AMBER" || expiryClass === "WATCH"
      ? Clock
      : CheckCircle2;
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded border text-xs font-medium ${cfg.bg} ${cfg.text} ${cfg.border}`}
    >
      <Icon className="w-3 h-3" aria-hidden="true" />
      <span>{cfg.label}</span>
    </span>
  );
};

export const ColdChainTag: React.FC = () => (
  <span
    className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-sky-500/15 border border-sky-400/35 text-sky-300 text-[11px] font-medium"
    title="Cold chain 2–8°C required"
  >
    <Snowflake className="w-3 h-3" aria-hidden="true" />
    <span>Cold</span>
  </span>
);

export const Panel: React.FC<{
  children: React.ReactNode;
  className?: string;
  critical?: boolean;
}> = ({ children, className = "", critical = false }) => (
  <div
    className={`rounded-xl border border-hairline bg-surface/90 backdrop-blur-sm ${
      critical ? "critical-glow" : ""
    } ${className}`}
  >
    {children}
  </div>
);

export const KpiCard: React.FC<{
  label: string;
  value: string;
  sub?: string;
  accent?: "critical" | "high" | "low" | "overstock" | "ai" | "default";
}> = ({ label, value, sub, accent = "default" }) => {
  const accentMap = {
    critical: "text-risk-critical",
    high: "text-risk-high",
    low: "text-risk-low",
    overstock: "text-risk-overstock",
    ai: "text-ai",
    default: "text-txt",
  };
  return (
    <Panel className="p-4" critical={accent === "critical"}>
      <div className="text-xs uppercase tracking-wider text-muted font-medium">{label}</div>
      <div className={`mt-1.5 text-2xl font-semibold tabular-nums ${accentMap[accent]}`}>{value}</div>
      {sub && <div className="mt-1 text-xs text-muted tabular-nums">{sub}</div>}
    </Panel>
  );
};

export const SkeletonBlock: React.FC<{ rows?: number }> = ({ rows = 5 }) => (
  <div className="space-y-2.5 animate-pulse p-4">
    {Array.from({ length: rows }).map((_, i) => (
      <div key={i} className="h-10 rounded-lg bg-raised/80 border border-hairline/50" />
    ))}
  </div>
);

export const EmptyState: React.FC<{ title: string; description: string; action?: React.ReactNode }> = ({
  title,
  description,
  action,
}) => (
  <div className="rounded-xl border border-dashed border-hairline bg-surface/50 p-8 text-center">
    <div className="text-sm font-medium text-txt">{title}</div>
    <p className="mt-1 text-xs text-muted max-w-md mx-auto">{description}</p>
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({ message, onRetry }) => (
  <div className="rounded-xl border border-risk-critical/40 bg-risk-critical/10 p-6 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
    <div>
      <div className="text-sm font-semibold text-risk-critical">Unable to load intelligence data</div>
      <div className="text-xs text-txt/80 mt-0.5">{message}</div>
    </div>
    {onRetry && (
      <button
        onClick={onRetry}
        className="inline-flex items-center gap-1.5 px-3 py-2 min-h-[44px] rounded-lg border border-hairline bg-raised hover:bg-surface text-xs font-medium"
      >
        <RefreshCw className="w-3.5 h-3.5" />
        <span>Retry</span>
      </button>
    )}
  </div>
);

export const ConfirmModal: React.FC<{
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  danger?: boolean;
  loading?: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}> = ({ open, title, description, confirmLabel = "Confirm", danger = false, loading = false, onCancel, onConfirm }) => {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4" role="dialog" aria-modal="true">
      <div className="w-full max-w-md rounded-xl border border-hairline bg-surface p-5 shadow-2xl">
        <h3 className="text-base font-semibold text-txt">{title}</h3>
        <p className="mt-2 text-sm text-muted">{description}</p>
        <div className="mt-5 flex justify-end gap-2.5">
          <button
            type="button"
            onClick={onCancel}
            disabled={loading}
            className="px-4 py-2 min-h-[44px] rounded-lg border border-hairline bg-raised text-sm text-txt hover:bg-surface disabled:opacity-50"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={loading}
            className={`px-4 py-2 min-h-[44px] rounded-lg text-sm font-medium text-ink disabled:opacity-50 ${
              danger ? "bg-risk-critical hover:opacity-90" : "bg-risk-low hover:opacity-90"
            }`}
          >
            {loading ? "Processing..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
};

// Basic form components
export const Button: React.FC<{
  children: React.ReactNode;
  onClick?: () => void;
  disabled?: boolean;
  variant?: "primary" | "outline" | "ghost";
  size?: "sm" | "md" | "lg";
  className?: string;
  type?: "button" | "submit" | "reset";
}> = ({ children, onClick, disabled, variant = "primary", size = "md", className = "", type = "button" }) => {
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
    <button type={type} onClick={onClick} disabled={disabled} className={`${base} ${variants[variant]} ${sizes[size]} ${className}`}>
      {children}
    </button>
  );
};

export const Input: React.FC<React.InputHTMLAttributes<HTMLInputElement> & { className?: string }> = ({
  className = "",
  ...props
}) => (
  <input
    className={`w-full px-3 py-2 rounded-lg border border-hairline bg-ink text-txt placeholder:text-muted focus:outline-none focus:border-ai focus:ring-1 focus:ring-ai transition-colors min-h-[44px] ${className}`}
    {...props}
  />
);

export const Select: React.FC<{
  value: string;
  onChange: (e: React.ChangeEvent<HTMLSelectElement>) => void;
  options: { value: string; label: string }[];
  placeholder: string;
  className?: string;
  required?: boolean;
}> = ({ value, onChange, options, placeholder, className = "", required }) => (
  <select value={value} onChange={onChange} required={required} className={`w-full px-3 py-2 rounded-lg border border-hairline bg-ink text-txt placeholder:text-muted focus:outline-none focus:border-ai focus:ring-1 focus:ring-ai transition-colors min-h-[44px] ${className}`}>
    <option value="">{placeholder}</option>
    {options.map((opt) => <option key={opt.value} value={opt.value}>{opt.label}</option>)}
  </select>
);

export const Badge: React.FC<{ children: React.ReactNode; variant?: "critical" | "warning" | "info" | "success"; className?: string }> = ({
  children,
  variant = "info",
  className = "",
}) => {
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
};

export const Card: React.FC<{ children: React.ReactNode; className?: string }> = ({ children, className = "" }) => (
  <div className={`bg-surface border border-hairline rounded-xl ${className}`}>{children}</div>
);

export const Tabs: React.FC<{ value: string; onValueChange: (v: string) => void; className?: string; children: React.ReactNode }> = ({
  value,
  onValueChange,
  className = "",
  children,
}) => <div className={className}>{children}</div>;

export const TabList: React.FC<{ className?: string; children: React.ReactNode }> = ({ className = "", children }) => (
  <div className={`flex gap-1 ${className}`} role="tablist">{children}</div>
);

export const Tab: React.FC<{ value: string; disabled?: boolean; className?: string; children: React.ReactNode }> = ({
  value,
  disabled,
  className = "",
  children,
}) => {
  return <button role="tab" className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${className}`} disabled={disabled}>{children}</button>;
};

export const TabPanels: React.FC<{ children: React.ReactNode }> = ({ children }) => <div>{children}</div>;

export const TabPanel: React.FC<{ value: string; className?: string; children: React.ReactNode }> = ({ value, className = "", children }) => (
  <div role="tabpanel" className={className}>{children}</div>
);
