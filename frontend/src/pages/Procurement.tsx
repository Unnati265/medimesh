// @ts-nocheck
import React, { useState, useMemo } from "react";
import { ShoppingCart, Truck, DollarSign, RotateCcw, AlertTriangle, ExternalLink, Filter, Search, ChevronUp, ChevronDown, CheckCircle, XCircle, Info, Shield, Clock, Sparkles, Plus } from "lucide-react";
import { useIntelProcurement } from "../api/hooks";
import { formatNumber, formatCurrency, cleanSimName } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";
import { Link } from "react-router-dom";
import { Button, Input, Badge, Tabs, TabList, Tab, TabPanels, TabPanel } from "../components/ui/Primitives";

const urgencyOptions = [
  { value: "", label: "All Urgencies" },
  { value: "EMERGENCY_BRIDGE", label: "Emergency Bridge" },
  { value: "ORDER_NOW", label: "Order Now" },
  { value: "SCHEDULED", label: "Scheduled" },
];

const supplierOptions = [
  { value: "", label: "All Suppliers" },
  { value: "Central Medical Stores (simulated)", label: "Central Medical Stores" },
  { value: "Regional Distributor Mysuru (simulated)", label: "Regional Distributor Mysuru" },
  { value: "Cold Chain Biologics (simulated)", label: "Cold Chain Biologics" },
];

export default function Procurement() {
  const [urgencyFilter, setUrgencyFilter] = useState("");
  const [supplierFilter, setSupplierFilter] = useState("");
  const [search, setSearch] = useState("");
  const [activeTab, setActiveTab] = useState<"recommendations" | "by_supplier">("recommendations");

  const { data, isLoading } = useIntelProcurement();

  const recommendations = data?.recommendations ?? [];
  const bySupplier = data?.by_supplier ?? [];
  const totalCostAvoided = data?.total_cost_avoided ?? 0;

  const filteredRecs = useMemo(() => {
    return recommendations.filter((r) => {
      if (urgencyFilter && r.urgency !== urgencyFilter) return false;
      if (supplierFilter && r.supplier_name !== supplierFilter) return false;
      if (search) {
        const q = search.toLowerCase();
        if (
          !r.facility_name.toLowerCase().includes(q) &&
          !r.facility_code.toLowerCase().includes(q) &&
          !r.medicine_name.toLowerCase().includes(q) &&
          !r.medicine_code.toLowerCase().includes(q) &&
          !r.supplier_name.toLowerCase().includes(q)
        ) return false;
      }
      return true;
    });
  }, [recommendations, urgencyFilter, supplierFilter, search]);

  if (isLoading && recommendations.length === 0) {
    return (
      <div className="space-y-4" role="status" aria-label="Loading procurement">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-txt">Procurement</h1>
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

  const emergencyCount = filteredRecs.filter(r => r.urgency === "EMERGENCY_BRIDGE").length;
  const orderNowCount = filteredRecs.filter(r => r.urgency === "ORDER_NOW").length;
  const scheduledCount = filteredRecs.filter(r => r.urgency === "SCHEDULED").length;
  const totalCost = filteredRecs.reduce((sum, r) => sum + r.total_cost, 0);
  const totalQty = filteredRecs.reduce((sum, r) => sum + r.recommended_qty, 0);
  const totalAvoided = filteredRecs.reduce((sum, r) => sum + r.cost_avoided_by_redistribution, 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-txt">Procurement</h1>
          <p className="text-muted text-sm">
            {filteredRecs.length} recommendations • {formatNumber(totalQty)} units • {formatCurrency(totalCost)} total
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="success" className="bg-risk-low/15 text-risk-low border-risk-low/30">
            Redistribution Saved: {formatCurrency(totalCostAvoided)}
          </Badge>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <MetricCard title="Emergency Bridge" value={emergencyCount} icon={AlertTriangle} iconColor="risk-critical" />
        <MetricCard title="Order Now" value={orderNowCount} icon={Truck} iconColor="risk-high" />
        <MetricCard title="Scheduled" value={scheduledCount} icon={Clock} iconColor="risk-medium" />
        <MetricCard title="Total Cost" value={formatCurrency(totalCost)} icon={DollarSign} iconColor="ai" />
        <MetricCard title="Redistribution Saved" value={formatCurrency(totalAvoided)} icon={RotateCcw} iconColor="risk-low" />
      </div>

      {/* Filters */}
      <div className="bg-surface border border-hairline rounded-xl p-4">
        <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
          <div className="relative sm:col-span-2">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted" />
            <Input
              placeholder="Search facility, medicine, supplier…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-10"
            />
          </div>
          <Select
            value={urgencyFilter}
            onChange={(e) => setUrgencyFilter(e.target.value)}
            options={urgencyOptions}
            placeholder="Urgency"
          />
          <Select
            value={supplierFilter}
            onChange={(e) => setSupplierFilter(e.target.value)}
            options={supplierOptions}
            placeholder="Supplier"
          />
        </div>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as typeof activeTab)} className="space-y-4">
        <TabList className="bg-surface border border-hairline rounded-lg p-1">
          <Tab value="recommendations">Recommendations ({filteredRecs.length})</Tab>
          <Tab value="by_supplier">By Supplier ({bySupplier.length})</Tab>
        </TabList>

        <TabPanels>
          {/* Recommendations Tab */}
          <TabPanel value="recommendations" className="space-y-4">
            {filteredRecs.length > 0 ? (
              <div className="space-y-3">
                {filteredRecs.map((rec) => (
                  <ProcurementCard key={rec.recommendation_key} rec={rec} />
                ))}
              </div>
            ) : (
              <div className="text-center py-12 text-muted">
                <ShoppingCart className="w-12 h-12 mx-auto mb-4 opacity-30" />
                <p>No procurement recommendations match your filters</p>
              </div>
            )}
          </TabPanel>

          {/* By Supplier Tab */}
          <TabPanel value="by_supplier" className="space-y-4">
            {bySupplier.length > 0 ? (
              <div className="space-y-4">
                {bySupplier.map((supplier) => (
                  <SupplierCard key={supplier.supplier_id} supplier={supplier} />
                ))}
              </div>
            ) : (
              <div className="text-center py-12 text-muted">
                <Truck className="w-12 h-12 mx-auto mb-4 opacity-30" />
                <p>No supplier data available</p>
              </div>
            )}
          </TabPanel>
        </TabPanels>
      </Tabs>
    </div>
  );
}

function MetricCard({ title, value, icon: Icon, iconColor }: { title: string; value: string | number; icon: React.ComponentType<{ className?: string }>; iconColor: string }) {
  return (
    <div className="bg-surface border border-hairline rounded-xl p-4">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-muted uppercase tracking-wide">{title}</p>
          <p className="text-xl font-bold text-txt mt-1">{value}</p>
        </div>
        <div className={`p-2 rounded-lg bg-${iconColor}/15 text-${iconColor}`}>
          <Icon className="w-5 h-5" />
        </div>
      </div>
    </div>
  );
}

function ProcurementCard({ rec }: { rec: any }) {
  const urgencyColors: Record<string, { variant: "critical" | "warning" | "info" | "success"; icon: React.ComponentType<{ className?: string }> }> = {
    EMERGENCY_BRIDGE: { variant: "critical", icon: AlertTriangle },
    ORDER_NOW: { variant: "warning", icon: Truck },
    SCHEDULED: { variant: "info", icon: Clock },
  };
  const { variant, icon: Icon } = urgencyColors[rec.urgency] || { variant: "info", icon: Clock };
  const riskCfg = RISK_COLORS[(rec.risk_class in RISK_COLORS ? rec.risk_class : "LOW") as RiskClass];

  return (
    <div className="bg-surface border border-hairline rounded-xl p-4 hover:bg-raised/30 transition-colors">
      <div className="flex items-start justify-between">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-2">
            <Badge variant={variant}>{rec.urgency}</Badge>
            <Badge variant={rec.is_emergency ? "critical" : "info"} className="text-[10px]">
              {rec.is_emergency ? "Emergency" : "Standard"}
            </Badge>
            <span className="text-xs text-muted">{rec.facility_code}</span>
            <span className="text-muted">•</span>
            <span className="font-medium text-txt">{cleanSimName(rec.medicine_name)}</span>
            <span className="text-muted">({rec.medicine_code})</span>
            <Badge variant={rec.ved_class === "V" ? "critical" : rec.ved_class === "E" ? "warning" : "info"} className="text-[10px]">
              {rec.ved_class}
            </Badge>
          </div>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            <div>
              <p className="text-muted">Qty</p>
              <p className="font-bold text-xl text-ai">{formatNumber(rec.recommended_qty)} {rec.unit_label}</p>
            </div>
            <div>
              <p className="text-muted">Cost</p>
              <p className="font-bold text-lg">{formatCurrency(rec.total_cost)}</p>
            </div>
            <div>
              <p className="text-muted">Lead Time</p>
              <p className="font-medium">{rec.effective_lead_days.toFixed(1)}d</p>
            </div>
            <div>
              <p className="text-muted">Order By</p>
              <p className="font-medium">{new Date(rec.order_by_date).toLocaleDateString()}</p>
            </div>
          </div>
          <div className="mt-3 flex items-center gap-4 text-xs text-muted">
            <span className="flex items-center gap-1">
              <DollarSign className="w-3 h-3" />
              Unit: {formatCurrency(rec.unit_price)}
            </span>
            <span className="flex items-center gap-1">
              <Shield className="w-3 h-3" />
              ROP: {rec.rop.toFixed(1)}
            </span>
            <span className="flex items-center gap-1">
              <Clock className="w-3 h-3" />
              Gap: {rec.gap_days.toFixed(1)}d
            </span>
            <span className="flex items-center gap-1">
              <Sparkles className="w-3 h-3" />
              Supplier: {rec.supplier_name}
            </span>
          </div>
          {rec.qty_avoided_by_redistribution > 0 && (
            <div className="mt-3 p-3 rounded-lg bg-risk-low/10 border border-risk-low/30">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-risk-low">Redistribution Savings</span>
                <Badge variant="success" className="text-xs">
                  {formatNumber(rec.qty_avoided_by_redistribution)} units avoided • {formatCurrency(rec.cost_avoided_by_redistribution)} saved
                </Badge>
              </div>
              <div className="mt-1 text-xs text-muted">
                Baseline was {formatNumber(rec.baseline_qty)} units ({formatCurrency(rec.baseline_cost)}) at {rec.baseline_urgency}
              </div>
            </div>
          )}
        </div>
        <div className="flex flex-col items-end gap-2">
          <Link
            to={`/inventory/${rec.facility_id}/${rec.medicine_id}`}
            className="inline-flex items-center gap-1 text-xs text-ai hover:underline min-h-[44px] min-w-[44px] px-2"
          >
            <ExternalLink className="w-3 h-3" />
            Detail
          </Link>
        </div>
      </div>
    </div>
  );
}

function SupplierCard({ supplier }: { supplier: any }) {
  const emergencyCount = supplier.emergency_lines;
  const hasEmergency = emergencyCount > 0;

  return (
    <div className="bg-surface border border-hairline rounded-xl p-4">
      <div className="flex items-start justify-between mb-3">
        <div>
          <h3 className="font-semibold text-txt">{supplier.supplier_name}</h3>
          <p className="text-sm text-muted mt-1">{supplier.line_count} line items • {formatNumber(supplier.total_units)} units</p>
        </div>
        <div className="text-right">
          <p className="font-bold text-lg text-txt">{formatCurrency(supplier.total_cost)}</p>
          {supplier.total_cost_avoided > 0 && (
            <p className="text-sm text-risk-low flex items-center justify-end gap-1">
              <RotateCcw className="w-3 h-3" />
              Saved {formatCurrency(supplier.total_cost_avoided)}
            </p>
          )}
        </div>
      </div>
      <div className="flex flex-wrap gap-2">
        <Badge variant={hasEmergency ? "critical" : "info"} className="text-xs">
          {emergencyCount} Emergency
        </Badge>
        <Badge variant="info" className="text-xs">
          {supplier.line_count - emergencyCount} Standard
        </Badge>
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