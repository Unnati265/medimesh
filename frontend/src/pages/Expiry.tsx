// @ts-nocheck
import React, { useState, useMemo } from "react";
import { CalendarClock, AlertTriangle, PackageSearch, Trash2, RotateCcw, ExternalLink, Filter, Search, ChevronUp, ChevronDown, Boxes, Truck } from "lucide-react";
import { useIntelExpiry } from "../api/hooks";
import { formatNumber, formatCurrency, cleanSimName } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";
import { Link } from "react-router-dom";
import { Button, Input, Badge, Tabs, TabList, Tab, TabPanels, TabPanel } from "../components/ui/Primitives";

const expiryOptions = [
  { value: "", label: "All Classes" },
  { value: "EXPIRED", label: "Expired" },
  { value: "RED", label: "Red (≤30d waste)" },
  { value: "AMBER", label: "Amber (≤90d waste)" },
  { value: "WATCH", label: "Watch (≤30d)" },
  { value: "GREEN", label: "Green" },
];

const facilityOptions = [
  { value: "", label: "All Facilities" },
  { value: "F-A", label: "F-A Hunsur CHC" },
  { value: "F-B", label: "F-B Mysuru DH" },
  { value: "F-C", label: "F-C Nanjangud TH" },
  { value: "F-D", label: "F-D T. Narasipura PHC" },
  { value: "F-E", label: "F-E H.D. Kote CHC" },
  { value: "F-F", label: "F-F Periyapatna PHC" },
];

const bucketOrder = ["expired", "le_30", "le_60", "le_90"];
const bucketLabels: Record<string, string> = {
  expired: "Expired (< 1 day)",
  le_30: "1 – 30 days",
  le_60: "31 – 60 days",
  le_90: "61 – 90 days",
};

export default function Expiry() {
  const [expiryFilter, setExpiryFilter] = useState("");
  const [facilityFilter, setFacilityFilter] = useState("");
  const [search, setSearch] = useState("");
  const [activeTab, setActiveTab] = useState<"buckets" | "batches">("buckets");

  const { data, isLoading } = useIntelExpiry({
    expiry_class: expiryFilter || undefined,
    facility_id: facilityFilter || undefined,
  });

  const buckets = data?.buckets ?? [];
  const items = data?.items ?? [];

  const filteredItems = useMemo(() => {
    return items.filter((item) => {
      if (search) {
        const q = search.toLowerCase();
        if (
          !item.facility_name.toLowerCase().includes(q) &&
          !item.facility_code.toLowerCase().includes(q) &&
          !item.medicine_name.toLowerCase().includes(q) &&
          !item.medicine_code.toLowerCase().includes(q) &&
          !item.batch_no.toLowerCase().includes(q)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [items, search]);

  const sortedItems = useMemo(() => {
    const order: Record<string, number> = { EXPIRED: 0, RED: 1, AMBER: 2, WATCH: 3, GREEN: 4 };
    return [...filteredItems].sort((a, b) => {
      const aOrder = order[a.expiry_class] ?? 9;
      const bOrder = order[b.expiry_class] ?? 9;
      if (aOrder !== bOrder) return aOrder - bOrder;
      return a.days_to_expiry - b.days_to_expiry;
    });
  }, [filteredItems]);

  if (isLoading && items.length === 0) {
    return (
      <div className="space-y-4" role="status" aria-label="Loading expiry data">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-txt">Expiry Intelligence</h1>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 animate-pulse">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="p-4 rounded-xl bg-surface border border-hairline">
              <div className="h-4 w-1/4 bg-raised rounded mb-2" />
              <div className="h-8 w-1/2 bg-raised rounded" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  const totalWastageBefore = data?.total_wastage_value_before ?? 0;
  const totalWastageAfter = data?.total_wastage_value_after ?? 0;
  const expiredQuarantineValue = data?.expired_quarantine_value ?? 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-txt">Expiry Intelligence</h1>
          <p className="text-muted text-sm">
            {items.length} batches tracked
            {expiryFilter && ` • ${expiryFilter}`}
            {facilityFilter && ` • ${facilityOptions.find(f => f.value === facilityFilter)?.label}`}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="info" className="bg-ai/15 text-ai border-ai/30">
            Before: {formatCurrency(totalWastageBefore)}
          </Badge>
          <Badge variant="success" className="bg-risk-low/15 text-risk-low border-risk-low/30">
            After: {formatCurrency(totalWastageAfter)}
          </Badge>
          <Badge variant="warning" className="bg-risk-medium/15 text-risk-medium border-risk-medium/30">
            Quarantined: {formatCurrency(expiredQuarantineValue)}
          </Badge>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-surface border border-hairline rounded-xl p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="relative lg:col-span-2">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted" />
            <Input
              placeholder="Search batch, facility, medicine…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-10"
            />
          </div>
          <Select
            value={expiryFilter}
            onChange={(e) => setExpiryFilter(e.target.value)}
            options={expiryOptions}
            placeholder="Expiry Class"
          />
          <Select
            value={facilityFilter}
            onChange={(e) => setFacilityFilter(e.target.value)}
            options={facilityOptions}
            placeholder="Facility"
          />
        </div>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as typeof activeTab)} className="space-y-4">
        <TabList className="bg-surface border border-hairline rounded-lg p-1">
          <Tab value="buckets">Timeline Buckets</Tab>
          <Tab value="batches">Batch Table ({sortedItems.length})</Tab>
        </TabList>

        <TabPanels>
          {/* Buckets Tab */}
          <TabPanel value="buckets" className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {bucketOrder.map((bucketKey) => {
                const bucket = buckets.find((b) => b.bucket === bucketKey);
                if (!bucket) return null;
                const isExpired = bucketKey === "expired";
                const isCritical = bucketKey === "le_30" && bucket.wastage_units_p50 > 0;
                return (
                  <div
                    key={bucketKey}
                    className={`p-4 rounded-xl bg-surface border ${
                      isExpired ? "border-risk-critical/30 bg-risk-critical/5" :
                      isCritical ? "border-risk-high/30 bg-risk-high/5" :
                      "border-hairline"
                    }`}
                  >
                    <div className="flex items-center justify-between mb-2">
                      <h3 className="font-medium text-txt">{bucketLabels[bucketKey]}</h3>
                      <Badge
                        variant={isExpired ? "critical" : isCritical ? "warning" : "info"}
                        className="text-[10px]"
                      >
                        {bucket.batch_count} batches
                      </Badge>
                    </div>
                    <div className="space-y-1 text-sm">
                      <div className="flex justify-between">
                        <span className="text-muted">Units</span>
                        <span className="font-medium text-txt">{formatNumber(bucket.total_units)}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted">P50 Waste</span>
                        <span className="font-medium text-risk-medium">{formatNumber(bucket.wastage_units_p50)}</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-muted">P50 Value</span>
                        <span className="font-medium text-risk-medium">{formatCurrency(bucket.wastage_value_p50)}</span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Summary Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <MetricCard
                title="Total Wastage at Risk (Before)"
                value={formatCurrency(totalWastageBefore)}
                icon={AlertTriangle}
                iconColor="risk-high"
              />
              <MetricCard
                title="Total Wastage at Risk (After Redistribution)"
                value={formatCurrency(totalWastageAfter)}
                subtitle={totalWastageAfter < totalWastageBefore ? `Saved ${formatCurrency(totalWastageBefore - totalWastageAfter)}` : "No reduction"}
                icon={RotateCcw}
                iconColor="risk-low"
              />
              <MetricCard
                title="Expired/Quarantined Value"
                value={formatCurrency(expiredQuarantineValue)}
                subtitle="Requires write-off"
                icon={Trash2}
                iconColor="risk-critical"
              />
            </div>
          </TabPanel>

          {/* Batches Tab */}
          <TabPanel value="batches" className="space-y-4">
            <div className="bg-surface border border-hairline rounded-xl overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="bg-raised border-b border-hairline text-left text-xs font-semibold text-muted uppercase tracking-wider">
                      <th className="p-3">Batch</th>
                      <th className="p-3">Facility</th>
                      <th className="p-3">Medicine</th>
                      <th className="p-3">Expiry</th>
                      <th className="p-3">Days</th>
                      <th className="p-3">Qty</th>
                      <th className="p-3">Class</th>
                      <th className="p-3">P50 Waste</th>
                      <th className="p-3">P50 Value</th>
                      <th className="p-3">P10 Waste</th>
                      <th className="p-3">Action</th>
                      <th className="p-3">Detail</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-hairline">
                    {sortedItems.length > 0 ? (
                      sortedItems.map((item) => (
                        <tr key={item.batch_id} className="hover:bg-raised/50">
                          <td className="p-3 font-mono text-txt">{item.batch_no}</td>
                          <td className="p-3">
                            <div className="font-medium text-txt">{item.facility_code}</div>
                            <div className="text-xs text-muted truncate max-w-xs">{cleanSimName(item.facility_name)}</div>
                          </td>
                          <td className="p-3">
                            <div className="font-medium text-txt">{item.medicine_code}</div>
                            <div className="text-xs text-muted truncate max-w-xs">{cleanSimName(item.medicine_name)}</div>
                          </td>
                          <td className="p-3 text-muted">{new Date(item.expiry_date).toLocaleDateString()}</td>
                          <td className="p-3">{item.days_to_expiry}d</td>
                          <td className="p-3">{formatNumber(item.qty_on_hand)} {item.unit_label}</td>
                          <td className="p-3">
                            <Badge
                              variant={
                                item.expiry_class === "EXPIRED" ? "critical" :
                                item.expiry_class === "RED" ? "critical" :
                                item.expiry_class === "AMBER" ? "warning" :
                                item.expiry_class === "WATCH" ? "info" : "success"
                              }
                            >
                              {item.expiry_class}
                            </Badge>
                          </td>
                          <td className="p-3 text-risk-medium">{item.wastage_qty_p50 > 0 ? item.wastage_qty_p50.toFixed(1) : "—"}</td>
                          <td className="p-3 text-risk-medium">{item.wastage_value_p50 > 0 ? formatCurrency(item.wastage_value_p50) : "—"}</td>
                          <td className="p-3 text-muted">{item.wastage_qty_p10 > 0 ? item.wastage_qty_p10.toFixed(1) : "—"}</td>
                          <td className="p-3">
                            <Badge variant="info" className="text-[10px]">{item.recommended_action}</Badge>
                          </td>
                          <td className="p-3 text-xs text-muted max-w-xs truncate">{item.action_detail}</td>
                        </tr>
                      ))
                    ) : (
                      <tr>
                        <td colSpan={12} className="p-12 text-center text-muted">
                          No batches match your filters
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </div>
  );
}

function MetricCard({ title, value, subtitle, icon: Icon, iconColor }: { title: string; value: string; subtitle?: string; icon: React.ComponentType<{ className?: string }>; iconColor: string }) {
  return (
    <div className="bg-surface border border-hairline rounded-xl p-4">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-muted uppercase tracking-wide">{title}</p>
          <p className="text-xl font-bold text-txt mt-1">{value}</p>
          {subtitle && <p className="text-xs text-muted mt-1">{subtitle}</p>}
        </div>
        <div className={`p-2 rounded-lg bg-${iconColor}/15 text-${iconColor}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </div>
  );
}

function Select({ value, onChange, options, placeholder, className = "" }) {
  return (
    <select value={value} onChange={onChange} className={`w-full px-3 py-2 rounded-lg border border-hairline bg-ink text-txt placeholder:text-muted focus:outline-none focus:border-ai focus:ring-1 focus:ring-ai transition-colors min-h-[44px] ${className}`}>
      <option value="">{placeholder}</option>
      {options.map((opt) => (
        <option key={opt.value} value={opt.value}>{opt.label}</option>
      ))}
    </select>
  );
}