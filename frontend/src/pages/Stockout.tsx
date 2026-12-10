// @ts-nocheck
import React, { useState, useMemo } from "react";
import { AlertTriangle, TrendingUp, PackageSearch, ChevronRight, ChevronLeft, Filter, Search, ChevronUp, ChevronDown, ExternalLink } from "lucide-react";
import { useIntelRisks } from "../api/hooks";
import { formatNumber, cleanSimName } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";
import { Link } from "react-router-dom";
import { Button, Input, Badge } from "../components/ui/Primitives";

const riskOptions = [
  { value: "", label: "All Risks" },
  { value: "CRITICAL", label: "Critical" },
  { value: "HIGH", label: "High" },
  { value: "MEDIUM", label: "Medium" },
  { value: "LOW", label: "Low" },
];

const vedOptions = [
  { value: "", label: "All VED" },
  { value: "V", label: "Vital (V)" },
  { value: "E", label: "Essential (E)" },
  { value: "D", label: "Desirable (D)" },
];

const sortOptions = [
  { value: "risk_score", label: "Risk Score" },
  { value: "p50_stockout_days", label: "Cover Days" },
  { value: "stockout_prob", label: "Stockout Probability" },
];

export default function Stockout() {
  const [riskFilter, setRiskFilter] = useState("");
  const [vedFilter, setVedFilter] = useState("");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState<"risk_score" | "p50_stockout_days" | "stockout_prob">("risk_score");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);
  const pageSize = 50;

  const { data, isLoading } = useIntelRisks({
    risk_class: riskFilter || undefined,
    ved: vedFilter || undefined,
    sort_by: sortBy,
  });

  const items = data?.items ?? [];

  const sortedItems = useMemo(() => {
    return [...items].sort((a, b) => {
      let aVal: any, bVal: any;
      switch (sortBy) {
        case "risk_score":
          aVal = a.risk_score;
          bVal = b.risk_score;
          break;
        case "p50_stockout_days":
          aVal = a.p50_stockout_days ?? 999;
          bVal = b.p50_stockout_days ?? 999;
          break;
        case "stockout_prob":
          aVal = a.stockout_prob_in_lead;
          bVal = b.stockout_prob_in_lead;
          break;
        default:
          return 0;
      }
      if (sortDir === "asc") return aVal - bVal;
      return bVal - aVal;
    });
  }, [items, sortBy, sortDir]);

  const filteredItems = useMemo(() => {
    return sortedItems.filter((item) => {
      if (search) {
        const q = search.toLowerCase();
        if (
          !item.facility_name.toLowerCase().includes(q) &&
          !item.facility_code.toLowerCase().includes(q) &&
          !item.medicine_name.toLowerCase().includes(q) &&
          !item.medicine_code.toLowerCase().includes(q)
        ) {
          return false;
        }
      }
      return true;
    });
  }, [sortedItems, search]);

  const totalPages = Math.ceil(filteredItems.length / pageSize);
  const paginatedItems = filteredItems.slice((page - 1) * pageSize, page * pageSize);

  const handleSort = (field: typeof sortBy) => {
    if (sortBy === field) {
      setSortDir(sortDir === "asc" ? "desc" : "asc");
    } else {
      setSortBy(field);
      setSortDir("desc");
    }
    setPage(1);
  };

  const SortIcon = ({ field }: { field: typeof sortBy }) => {
    if (sortBy !== field) return <ChevronUp className="w-4 h-4 text-muted" />;
    return sortDir === "asc" ? <ChevronUp className="w-4 h-4 text-ai" /> : <ChevronDown className="w-4 h-4 text-ai" />;
  };

  if (isLoading && items.length === 0) {
    return (
      <div className="space-y-4" role="status" aria-label="Loading stockout risks">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-txt">Stockout Risk</h1>
        </div>
        <div className="bg-surface border border-hairline rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="bg-raised border-b border-hairline">
                  {["Facility", "Medicine", "VED", "Usable", "Cover", "Risk", "Prob", "Trend", "Lead Time"].map((h) => (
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
                    <td className="px-4 py-3"><div className="h-4 w-24 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-20 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-20 bg-raised rounded" /></td>
                    <td className="px-4 py-3"><div className="h-4 w-20 bg-raised rounded" /></td>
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
          <h1 className="text-2xl font-bold text-txt">Stockout Risk</h1>
          <p className="text-muted text-sm">
            {filteredItems.length} facility-medicine pairs
            {riskFilter && ` • Risk: ${riskFilter}`}
            {vedFilter && ` • VED: ${vedFilter}`}
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-surface border border-hairline rounded-xl p-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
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
            placeholder="Risk Level"
          />
          <Select
            value={vedFilter}
            onChange={(e) => { setVedFilter(e.target.value); setPage(1); }}
            options={vedOptions}
            placeholder="VED Class"
          />
          <Select
            value={sortBy}
            onChange={(e) => { handleSort(e.target.value as typeof sortBy); }}
            options={sortOptions.map(o => ({ value: o.value, label: o.label }))}
            placeholder="Sort By"
            className="w-auto"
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
                  { key: "usable", label: "Usable" },
                  { key: "cover", label: "Cover (d)" },
                  { key: "risk", label: "Risk" },
                  { key: "prob", label: "Stockout %" },
                  { key: "trend", label: "Trend" },
                  { key: "lead", label: "Lead (d)" },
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
                  Action
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {paginatedItems.length > 0 ? (
                paginatedItems.map((item) => (
                  <tr key={`${item.facility_id}-${item.medicine_id}`} className="hover:bg-raised/50">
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
                      {item.cold_chain_required && <span className="ml-1 text-xs text-sky-400" title="Cold chain">❄</span>}
                    </td>
                    <td className="px-4 py-3 text-sm text-txt">
                      {formatNumber(item.usable_stock)}
                      {item.is_overstock && <span className="ml-1 text-xs text-risk-low">(overstock)</span>}
                    </td>
                    <td className="px-4 py-3">
                      {item.p50_stockout_days !== null && item.p50_stockout_days !== undefined ? (
                        <span className={
                          item.p50_stockout_days <= 3 ? "text-risk-critical font-medium" :
                          item.p50_stockout_days <= 7 ? "text-risk-high" :
                          item.p50_stockout_days <= 14 ? "text-risk-medium" : "text-risk-low"
                        }>
                          {item.p50_stockout_days.toFixed(1)}
                        </span>
                      ) : (
                        <span className="text-muted">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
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
                      <span className="ml-1 text-xs font-mono text-muted">{item.risk_score.toFixed(1)}</span>
                    </td>
                    <td className="px-4 py-3 text-sm font-mono">
                      {(item.stockout_prob_in_lead * 100).toFixed(1)}%
                    </td>
                    <td className="px-4 py-3 text-sm">
                      <span className={item.trend_pct > 0.1 ? "text-risk-high" : item.trend_pct < -0.1 ? "text-risk-low" : "text-muted"}>
                        {item.trend_pct >= 0 ? "+" : ""}{item.trend_pct.toFixed(1)}%
                      </span>
                    </td>
                    <td className="px-4 py-3 text-sm text-muted">{item.lead_time_eff_days.toFixed(1)}</td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/inventory/${item.facility_id}/${item.medicine_id}`}
                        className="inline-flex items-center gap-1 text-xs text-ai hover:underline min-h-[44px] min-w-[44px] px-2"
                      >
                        <ExternalLink className="w-3 h-3" />
                        Detail
                      </Link>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={10} className="px-4 py-12 text-center text-muted">
                    No stockout risks match your filters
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
              Showing {((page - 1) * pageSize) + 1} to {Math.min(page * pageSize, filteredItems.length)} of {filteredItems.length}
            </div>
            <div className="flex items-center gap-2">
              <Button variant="ghost" size="sm" onClick={() => setPage(1)} disabled={page === 1} aria-label="First page"><ChevronLeft className="w-4 h-4" /></Button>
              <Button variant="ghost" size="sm" onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} aria-label="Previous page"><ChevronLeft className="w-4 h-4" /></Button>
              <span className="px-3 text-sm font-mono text-txt">{page} / {totalPages}</span>
              <Button variant="ghost" size="sm" onClick={() => setPage(p => Math.min(totalPages, p + 1))} disabled={page === totalPages} aria-label="Next page"><ChevronRight className="w-4 h-4" /></Button>
              <Button variant="ghost" size="sm" onClick={() => setPage(totalPages)} disabled={page === totalPages} aria-label="Last page"><ChevronRight className="w-4 h-4" /></Button>
            </div>
          </div>
        )}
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