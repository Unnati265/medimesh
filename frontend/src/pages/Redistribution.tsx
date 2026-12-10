// @ts-nocheck
import React, { useState, useMemo } from "react";
import { Boxes, Truck, AlertTriangle, RotateCcw, ExternalLink, Filter, Search, ChevronUp, ChevronDown, CheckCircle, XCircle, Info, Shield, DollarSign, Clock, ArrowRight, Sparkles } from "lucide-react";
import { useIntelRedistribution } from "../api/hooks";
import { ProposalCard } from "../components/transfer/ProposalCard";
import { formatNumber, formatCurrency, cleanSimName } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";
import { Link } from "react-router-dom";
import { Button, Input, Badge, Tabs, TabList, Tab, TabPanels, TabPanel } from "../components/ui/Primitives";

const medicineOptions = [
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
];

export default function Redistribution() {
  const [medicineFilter, setMedicineFilter] = useState("");
  const [search, setSearch] = useState("");
  const [activeTab, setActiveTab] = useState<"proposals" | "unmatched">("proposals");

  const { data, isLoading } = useIntelRedistribution();

  const proposals = data?.proposals ?? [];
  const unmatched = data?.unmatched_shortages ?? [];

  const filteredProposals = useMemo(() => {
    return proposals.filter((p) => {
      if (medicineFilter && p.medicine_id !== Number(medicineFilter)) return false;
      if (search) {
        const q = search.toLowerCase();
        if (
          !p.donor_name.toLowerCase().includes(q) &&
          !p.receiver_name.toLowerCase().includes(q) &&
          !p.medicine_name.toLowerCase().includes(q)
        ) return false;
      }
      return true;
    });
  }, [proposals, medicineFilter, search]);

  const expiryDriven = filteredProposals.filter(p => p.is_expiry_driven);
  const shortageDriven = filteredProposals.filter(p => !p.is_expiry_driven);

  if (isLoading && proposals.length === 0) {
    return (
      <div className="space-y-4" role="status" aria-label="Loading redistribution">
        <div className="flex items-center justify-between">
          <h1 className="text-2xl font-bold text-txt">Redistribution</h1>
        </div>
        <div className="space-y-4 animate-pulse">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="p-4 rounded-xl bg-surface border border-hairline">
              <div className="h-4 w-1/4 bg-raised rounded mb-2" />
              <div className="h-8 w-1/2 bg-raised rounded" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  const totalWastageAvoided = filteredProposals.reduce((sum, p) => sum + p.wastage_avoided_value, 0);
  const totalQty = filteredProposals.reduce((sum, p) => sum + p.qty, 0);
  const totalCost = filteredProposals.reduce((sum, p) => sum + p.transport_cost, 0);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-txt">Redistribution</h1>
          <p className="text-muted text-sm">
            {filteredProposals.length} proposals • {totalQty} units • {formatCurrency(totalWastageAvoided)} wastage avoided
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge variant="info" className="bg-ai/15 text-ai border-ai/30">
            {expiryDriven.length} Expiry-driven
          </Badge>
          <Badge variant="warning" className="bg-risk-high/15 text-risk-high border-risk-high/30">
            {shortageDriven.length} Shortage-driven
          </Badge>
          <Badge variant={unmatched.length > 0 ? "critical" : "success"} className={unmatched.length > 0 ? "bg-risk-critical/15 text-risk-critical border-risk-critical/30" : "bg-risk-low/15 text-risk-low border-risk-low/30"}>
            {unmatched.length} Unmatched
          </Badge>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard title="Proposals" value={filteredProposals.length} icon={Boxes} iconColor="ai" />
        <MetricCard title="Total Units" value={formatNumber(totalQty)} icon={Truck} iconColor="risk-medium" />
        <MetricCard title="Wastage Avoided" value={formatCurrency(totalWastageAvoided)} icon={RotateCcw} iconColor="risk-low" />
        <MetricCard title="Transport Cost" value={formatCurrency(totalCost)} icon={DollarSign} iconColor="risk-high" />
      </div>

      {/* Filters */}
      <div className="bg-surface border border-hairline rounded-xl p-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="relative sm:col-span-2">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-muted" />
            <Input
              placeholder="Search donor, receiver, medicine…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-10"
            />
          </div>
          <Select
            value={medicineFilter}
            onChange={(e) => setMedicineFilter(e.target.value)}
            options={medicineOptions}
            placeholder="Medicine"
          />
        </div>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as typeof activeTab)} className="space-y-4">
        <TabList className="bg-surface border border-hairline rounded-lg p-1">
          <Tab value="proposals">Proposals ({filteredProposals.length})</Tab>
          <Tab value="unmatched">Unmatched Shortages ({unmatched.length})</Tab>
        </TabList>

        <TabPanels>
          {/* Proposals Tab */}
          <TabPanel value="proposals" className="space-y-4">
            {filteredProposals.length > 0 ? (
              <div className="space-y-4">
                {expiryDriven.length > 0 && (
                  <div>
                    <h3 className="text-sm font-semibold text-risk-low mb-3 flex items-center gap-2">
                      <Sparkles className="w-4 h-4" />
                      Expiry-Driven Transfers ({expiryDriven.length})
                    </h3>
                    <div className="space-y-3">
                      {expiryDriven.map((p) => (
                        <ProposalCard key={p.proposal_key} proposal={p} />
                      ))}
                    </div>
                  </div>
                )}
                {shortageDriven.length > 0 && (
                  <div>
                    <h3 className="text-sm font-semibold text-risk-high mb-3 flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4" />
                      Shortage-Driven Transfers ({shortageDriven.length})
                    </h3>
                    <div className="space-y-3">
                      {shortageDriven.map((p) => (
                        <ProposalCard key={p.proposal_key} proposal={p} />
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-12 text-muted">
                <Boxes className="w-12 h-12 mx-auto mb-4 opacity-30" />
                <p>No redistribution proposals match your filters</p>
              </div>
            )}
          </TabPanel>

          {/* Unmatched Tab */}
          <TabPanel value="unmatched" className="space-y-4">
            {unmatched.length > 0 ? (
              <div className="space-y-4">
                {unmatched.map((u, idx) => (
                  <UnmatchedCard key={idx} unmatched={u} />
                ))}
              </div>
            ) : (
              <div className="text-center py-12 text-muted">
                <CheckCircle className="w-12 h-12 mx-auto mb-4 text-risk-low" />
                <p>No unmatched shortages</p>
                <p className="text-sm mt-1">All shortage needs have feasible donor proposals</p>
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

function UnmatchedCard({ unmatched }: { unmatched: any }) {
  const riskCfg = RISK_COLORS[(unmatched.risk_class in RISK_COLORS ? unmatched.risk_class : "LOW") as RiskClass];

  return (
    <div className="bg-surface border border-hairline rounded-xl p-4 border-risk-critical/30">
      <div className="flex items-start justify-between mb-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Badge variant={unmatched.risk_class === "CRITICAL" ? "critical" : "warning"}>
              {unmatched.risk_class}
            </Badge>
            <span className="font-medium text-txt">{unmatched.facility_code}</span>
            <span className="text-muted">•</span>
            <span className="font-medium text-txt">{unmatched.medicine_code}</span>
          </div>
          <p className="text-sm text-muted">
            Need: {unmatched.remaining_need_qty} units • P50 stockout: {unmatched.p50_stockout_days?.toFixed(1) ?? ">" + unmatched.lead_time_eff_days}d • Lead time: {unmatched.lead_time_eff_days.toFixed(1)}d
          </p>
        </div>
      </div>
      <div className="space-y-2">
        {unmatched.candidate_rejections.slice(0, 3).map((r, i) => (
          <div key={i} className="p-3 rounded bg-ink border border-hairline">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <XCircle className="w-4 h-4 text-risk-critical" />
                <span className="font-medium">{r.donor_code}</span>
                <Badge variant="critical" className="text-[10px]">{r.first_failing_constraint}</Badge>
              </div>
            </div>
            <p className="text-xs text-muted ml-6">{r.reason}</p>
            {r.constraints.length > 0 && (
              <div className="mt-2 ml-6 space-y-1">
                {r.constraints.filter(c => !c.passed).slice(0, 2).map((c, ci) => (
                  <div key={ci} className="text-xs text-muted flex items-center gap-1">
                    <Info className="w-3 h-3" />
                    {c.name}: {c.detail}
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
        {unmatched.candidate_rejections.length > 3 && (
          <div className="text-xs text-muted text-center py-2">
            +{unmatched.candidate_rejections.length - 3} more blocked donors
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