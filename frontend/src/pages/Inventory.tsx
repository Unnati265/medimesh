import React, { useState, useMemo, useEffect } from "react";
import { Search, Filter, ChevronUp, ChevronDown, ChevronLeft, ChevronRight, PackageSearch, AlertTriangle, CalendarClock, Boxes, RotateCcw, ExternalLink } from "lucide-react";
import { useIntelRisks, useInventoryList } from "../api/hooks";
import { formatNumber, cleanSimName } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";
import { Button, Input, Select, Badge } from "../components/ui/Primitives";

const statusOptions = [
  { value: "", label: "All Status" },
  { value: "low", label: "Low Stock" },
  { value: "expiring", label: "Expiring" },
  { value: "surplus", label: "Surplus" },
  { value: "ok", label: "OK" },
];

const riskOptions = [
  { value: "", label: "All Risks" },
  { value: "CRITICAL", label: "Critical" },
  { value: "HIGH", label: "High" },
  { value: "MEDIUM", label: "Medium" },
  { value: "LOW", label: "Low" },
];

const sortOptions = [
  { value: "risk_score", label: "Risk Score" },
  { value: "cover_days", label: "Cover Days" },
  { value: "usable_stock", label: "Usable Stock" },
  { value: "nearest_expiry", label: "Nearest Expiry" },
  { value: "facility", label: "Facility" },
  { value: "medicine", label: "Medicine" },
];

export default function Inventory() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(50);
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [facilityFilter, setFacilityFilter] = useState("");
  const [medicineFilter, setMedicineFilter] = useState("");
  const [sortBy, setSortBy] = useState<"risk_score" | "cover_days" | "usable_stock" | "nearest_expiry" | "facility" | "medicine">("risk_score");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [includeBatches, setIncludeBatches] = useState(false);
  const [expandedRow, setExpandedRow] = useState<string | null>(null);

  const { data, isLoading } = useInventoryList({
    page,
    page_size: pageSize,
    search: search || undefined,
    risk: riskFilter || undefined,
    status: statusFilter || undefined,
    sort_by: sortBy,
    sort_dir: sortDir,
    include_batches: includeBatches,
  });

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = Math.ceil(total / pageSize);

  const handleSort = (field: typeof sortBy) => {
    if (sortBy === field) {
      setSortDir(sortDir === "asc" ? "desc" : "asc");
    } else {
      setSortBy(field);
      setSortDir("desc");
    }
  };

  const SortIcon = ({ field }: { field: typeof sortBy }) => {
    if (sortBy !== field) return <ChevronUp className="w-4 h-4 text-muted" />;
    return sortDir === "asc" ? <ChevronUp className="w-4 h-4 text-ai" /> : <ChevronDown className="w-4 h-4 text-ai" />;
  };

  if (isLoading && items.length === 0) {
    return (
      <div className="space-y-4" role="status" aria-label="Loading inventory">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-txt">Inventory</h1>
        </div>
        <div className="bg-surface border border-hairline rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="bg-raised border-b border-hairline">
                  {["Facility", "Medicine", "VED", "On Hand", "Usable", "Cover", "Risk", "Status"].map((h) => (
                    <th key={h} className="px-4 py-3 text-left text-xs font-semibold text-muted uppercase tracking-wider">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[...Array(5)].map((_, i) => (
                  <tr key={i} className="border-b border-hairline animate-pulse">
                    <td className="px-4 py-3"><div className="h-4 w-24 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-32 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-16 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-20 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-20 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-20 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-24 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-24 bg-raised rounded" /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-txt">Inventory</h1>
          <p className="text-muted text-sm">{total} facility-medicine pairs • Data v{data?.data_version}</p>
        </div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-sm text-muted">
            <input
              type="checkbox"
              checked={includeBatches}
              onChange={(e) => setIncludeBatches(e.target.checked)}
              className="rounded border-hairline bg-ink text-ai focus:ring-ai"
            />
            Show batches
          </label>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-surface border border-hairline rounded-xl p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-4">
          <div className="relative lg:col-span-2">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted" />
            <Input
              placeholder="Search facility, medicine, code…"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              className="pl-10"
            />
          </div>
          <Select
            value={riskFilter}
            onChange={(e) => { setRiskFilter(e.target.value); setPage(1); }}
            options={riskOptions}
            placeholder="Risk"
          />
          <Select
            value={statusFilter}
            onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
            options={statusOptions}
            placeholder="Status"
          />
          <Select
            value={facilityFilter}
            onChange={(e) => { setFacilityFilter(e.target.value); setPage(1); }}
            options={[
              { value: "", label: "All Facilities" },
              { value: "F-A", label: "F-A Hunsur CHC" },
              { value: "F-B", label: "F-B Mysuru DH" },
              { value: "F-C", label: "F-C Nanjangud TH" },
              { value: "F-D", label: "F-D T. Narasipura PHC" },
              { value: "F-E", label: "F-E H.D. Kote CHC" },
              { value: "F-F", label: "F-F Periyapatna PHC" },
            ]}
            placeholder="Facility"
          />
          <Select
            value={medicineFilter}
            onChange={(e) => { setMedicineFilter(e.target.value); setPage(1); }}
            options={[
              { value: "", label: "All Medicines" },
              { value: "MED-01", label: "Amoxicillin" },
              { value: "MED-02", label: "Insulin" },
              { value: "MED-03", label: "Metformin" },
              { value: "MED-04", label: "Paracetamol" },
              { value: "MED-05", label: "ORS" },
              { value: "MED-06", label: "Amlodipine" },
              { value: "MED-07", label: "Atorvastatin" },
              { value: "MED-08", label: "Ceftriaxone" },
              { value: "MED-09", label: "Metronidazole" },
              { value: "MED-10", label: "Salbutamol" },
              { value: "MED-11", label: "Oxytocin" },
              { value: "MED-12", label: "Iron-Folic" },
              { value: "MED-13", label: "Ondansetron" },
              { value: "MED-14", label: "Tetanus Toxoid" },
              { value: "MED-15", label: "Azithromycin" },
            ]}
            placeholder="Medicine"
          />
        </div>
      </div>

      {/* Table */}
      <div className="bg-surface border border-hairline rounded-xl overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full" role="grid">
            <thead>
              <tr className="bg-raised border-b border-hairline">
                {[
                  { key: "facility", label: "Facility" },
                  { key: "medicine", label: "Medicine" },
                  { key: "ved", label: "VED" },
                  { key: "on_hand", label: "On Hand" },
                  { key: "usable", label: "Usable" },
                  { key: "cover", label: "Cover (d)" },
                  { key: "risk", label: "Risk" },
                  { key: "status", label: "Status" },
                ].map((col) => (
                  <th
                    key={col.key}
                    className="px-4 py-3 text-left text-xs font-semibold text-muted uppercase tracking-wider cursor-pointer hover:text-txt"
                    onClick={() => handleSort(col.key as typeof sortBy)}
                    style={{ userSelect: "none" }}
                  >
                    <div className="flex items-center gap-1">
                      {col.label}
                      <SortIcon field={col.key as typeof sortBy} />
                    </div>
                  </th>
                ))}
                <th className="px-4 py-3 text-right text-xs font-semibold text-muted uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {items.length > 0 ? (
                items.map((item) => (
                  <React.Fragment key={`${item.facility_id}-${item.medicine_id}`}>
                    <tr
                      className={`hover:bg-raised/50 transition-colors ${expandedRow === `${item.facility_id}-${item.medicine_id}` ? "bg-ai/5" : ""}`}
                    >
                      <td className="px-4 py-3">
                        <div className="font-medium text-txt">{item.facility_code}</div>
                        <div className="text-xs text-muted truncate max-w-xs">{cleanSimName(item.facility_name)}</div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-txt">{item.medicine_code}</div>
                        <div className="text-xs text-muted truncate max-w-xs">{cleanSimName(item.medicine_name)}</div>
                      </td>
                      <td className="px-4 py-3">
                        <Badge
                          variant={item.ved_class === "V" ? "critical" : item.ved_class === "E" ? "warning" : "info"}
                          className="text-xs"
                        >
                          {item.ved_class}
                        </Badge>
                        {item.cold_chain_required && (
                          <span className="ml-1 text-xs text-sky-400" title="Cold chain required">❄</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-sm text-txt">{formatNumber(item.on_hand_total)}</td>
                      <td className="px-4 py-3 text-sm text-txt">
                        <span className={item.usable_stock < 10 ? "text-risk-high" : ""}>
                          {formatNumber(item.usable_stock)}
                        </span>
                        {item.expired_quarantine_qty > 0 && (
                          <span className="ml-1 text-xs text-risk-medium">({item.expired_quarantine_qty} exp)</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        {item.cover_days !== null && item.cover_days !== undefined ? (
                          <span className={
                            item.cover_days <= 3 ? "text-risk-critical font-medium" :
                            item.cover_days <= 7 ? "text-risk-high" :
                            item.cover_days <= 14 ? "text-risk-medium" : "text-risk-low"
                          }>
                            {item.cover_days.toFixed(1)}
                          </span>
                        ) : (
                          <span className="text-muted">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <Badge
                            variant={
                              item.risk_class === "CRITICAL" ? "critical" :
                              item.risk_class === "HIGH" ? "warning" :
                              item.risk_class === "MEDIUM" ? "info" : "success"
                            }
                            className="text-xs"
                          >
                            {item.risk_class}
                          </Badge>
                          <span className="text-xs text-muted font-mono">{item.risk_score.toFixed(1)}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <Badge
                          variant={
                            item.status_tag === "low" ? "critical" :
                            item.status_tag === "expiring" ? "warning" :
                            item.status_tag === "surplus" ? "info" : "success"
                          }
                          className="text-xs capitalize"
                        >
                          {item.status_tag}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <a
                          href={`/inventory/${item.facility_id}/${item.medicine_id}`}
                          className="inline-flex items-center gap-1 text-xs text-ai hover:underline"
                        >
                          <ExternalLink className="w-3 h-3" />
                          Detail
                        </a>
                      </td>
                    </tr>
                    {includeBatches && item.batches && item.batches.length > 0 && expandedRow === `${item.facility_id}-${item.medicine_id}` && (
                      <tr className="bg-ink/50">
                        <td colSpan={9} className="px-4 py-2">
                          <div className="ml-12 border-l-2 border-hairline pl-3 space-y-1">
                            {item.batches.map((batch) => (
                              <BatchRow key={batch.id} batch={batch} medicine={item} />
                            ))}
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                ))
              ) : (
                <tr>
                  <td colSpan={9} className="px-4 py-12 text-center text-muted">
                    No inventory records match your filters
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        {totalPages > 1 && (
          <div className="px-4 py-3 border-t border-hairline flex items-center justify-between">
            <div className="text-sm text-muted">
              Showing {((page - 1) * pageSize) + 1} to {Math.min(page * pageSize, total)} of {total}
            </div>
            <div className="flex items-center gap-2">
              <Select
                value={String(pageSize)}
                onChange={(e) => { setPageSize(Number(e.target.value)); setPage(1); }}
                options={[
                  { value: "25", label: "25" },
                  { value: "50", label: "50" },
                  { value: "100", label: "100" },
                  { value: "200", label: "200" },
                ]}
                placeholder="Page size"
                className="w-auto"
              />
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setPage(1)}
                disabled={page === 1}
                aria-label="First page"
              >
                <ChevronLeft className="w-4 h-4" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setPage(p => Math.max(1, p - 1))}
                disabled={page === 1}
                aria-label="Previous page"
              >
                <ChevronLeft className="w-4 h-4" />
              </Button>
              <span className="px-3 text-sm font-mono text-txt">
                {page} / {totalPages}
              </span>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setPage(p => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                aria-label="Next page"
              >
                <ChevronRight className="w-4 h-4" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setPage(totalPages)}
                disabled={page === totalPages}
                aria-label="Last page"
              >
                <ChevronRight className="w-4 h-4" />
              </Button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function BatchRow({ batch, medicine }: { batch: any; medicine: any }) {
  const expiryClass = batch.expiry_class;
  const expiryColors: Record<string, string> = {
    EXPIRED: "text-risk-critical",
    RED: "text-risk-high",
    AMBER: "text-risk-medium",
    WATCH: "text-risk-low",
    GREEN: "text-risk-low",
  };

  return (
    <div className="flex items-center gap-4 text-sm py-1.5">
      <span className="font-mono text-txt w-24">{batch.batch_no}</span>
      <span className="text-muted w-20">{new Date(batch.expiry_date).toLocaleDateString()}</span>
      <span className={`${expiryColors[expiryClass] || "text-muted"} font-medium w-16`}>
        {expiryClass}
      </span>
      <span className="text-txt w-16">{formatNumber(batch.qty_on_hand)} {medicine.unit_label}</span>
      <span className={`text-xs ${expiryColors[expiryClass] || "text-muted"}`}>
        {batch.wastage_qty_p50 > 0 ? `Waste: ${batch.wastage_qty_p50.toFixed(1)}` : "OK"}
      </span>
      <span className="text-xs text-muted">{batch.recommended_action}</span>
    </div>
  );
}