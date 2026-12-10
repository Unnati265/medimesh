// @ts-nocheck
import React, { useState, useRef } from "react";
import { PackageSearch, Trash2, Edit3, Upload, Download, FileText, AlertTriangle, CheckCircle, XCircle, Sparkles, Plus, Minus, RotateCcw } from "lucide-react";
import { useFacilities, useMedicines, useReceiveBatch, useAdjustBatch, useWriteoffExpired, useUpsertConsumption, useImportConsumption, useImportInventory } from "../api/hooks";
import { formatNumber, formatCurrency, cleanSimName } from "../lib/format";
import { RISK_COLORS, type RiskClass } from "../lib/risk";
import { Tabs, TabList, Tab, TabPanels, TabPanel } from "../components/ui/Primitives";
import { useToast } from "../components/ui/ToastContext";

export default function DataEntry() {
  const { showToast } = useToast();
  const { data: facilities } = useFacilities();
  const { data: medicines } = useMedicines();
  const activeFacilities = facilities?.filter(f => f.is_active) ?? [];
  const activeMedicines = medicines ?? [];

  const receiveMutation = useReceiveBatch();
  const adjustMutation = useAdjustBatch();
  const writeoffMutation = useWriteoffExpired();
  const consumptionMutation = useUpsertConsumption();
  const importConsumptionMutation = useImportConsumption();
  const importInventoryMutation = useImportInventory();

  const [activeTab, setActiveTab] = useState<"receive" | "adjust" | "writeoff" | "consumption" | "import">("receive");

  // Receive Batch Form
  const [receiveForm, setReceiveForm] = useState({
    facility_id: activeFacilities[0]?.id || "",
    medicine_id: activeMedicines[0]?.id || "",
    batch_no: "",
    manufacture_date: new Date().toISOString().split("T")[0],
    expiry_date: new Date(Date.now() + 365 * 24 * 60 * 60 * 1000).toISOString().split("T")[0],
    qty: 1,
    unit_cost: "",
    received_date: new Date().toISOString().split("T")[0],
    note: "",
  });

  const handleReceiveSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await receiveMutation.mutateAsync({
        ...receiveForm,
        facility_id: Number(receiveForm.facility_id),
        medicine_id: Number(receiveForm.medicine_id),
        qty: Number(receiveForm.qty),
        unit_cost: receiveForm.unit_cost ? Number(receiveForm.unit_cost) : undefined,
        note: receiveForm.note || undefined,
      });
      showToast("Batch received successfully", "success");
      setReceiveForm({ ...receiveForm, batch_no: "", qty: 1 });
    } catch (err: any) {
      showToast(err.response?.data?.error?.message || "Failed to receive batch", "error");
    }
  };

  // Adjust Batch Form
  const [adjustForm, setAdjustForm] = useState({
    batch_id: "",
    qty_delta: 0,
    reason: "",
  });
  const [selectedBatch, setSelectedBatch] = useState<any>(null);

  const handleAdjustSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await adjustMutation.mutateAsync({
        ...adjustForm,
        batch_id: Number(adjustForm.batch_id),
        qty_delta: Number(adjustForm.qty_delta),
      });
      showToast("Batch adjusted successfully", "success");
      setAdjustForm({ batch_id: "", qty_delta: 0, reason: "" });
      setSelectedBatch(null);
    } catch (err: any) {
      showToast(err.response?.data?.error?.message || "Failed to adjust batch", "error");
    }
  };

  // Writeoff Form
  const [writeoffForm, setWriteoffForm] = useState({
    batch_ids: [] as number[],
    facility_id: "",
    note: "",
  });

  const handleWriteoffSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await writeoffMutation.mutateAsync({
        batch_ids: writeoffForm.batch_ids.length > 0 ? writeoffForm.batch_ids : undefined,
        facility_id: writeoffForm.facility_id ? Number(writeoffForm.facility_id) : undefined,
        note: writeoffForm.note || undefined,
      });
      showToast("Expired batches written off", "success");
      setWriteoffForm({ batch_ids: [], facility_id: "", note: "" });
    } catch (err: any) {
      showToast(err.response?.data?.error?.message || "Failed to write off", "error");
    }
  };

  // Consumption Form
  const [consumptionForm, setConsumptionForm] = useState({
    facility_id: activeFacilities[0]?.id || "",
    medicine_id: activeMedicines[0]?.id || "",
    date: new Date().toISOString().split("T")[0],
    qty_dispensed: 1,
    note: "",
  });

  const handleConsumptionSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await consumptionMutation.mutateAsync({
        ...consumptionForm,
        facility_id: Number(consumptionForm.facility_id),
        medicine_id: Number(consumptionForm.medicine_id),
        qty_dispensed: Number(consumptionForm.qty_dispensed),
        note: consumptionForm.note || undefined,
      });
      showToast("Consumption recorded", "success");
      setConsumptionForm({ ...consumptionForm, qty_dispensed: 1 });
    } catch (err: any) {
      showToast(err.response?.data?.error?.message || "Failed to record consumption", "error");
    }
  };

  // Import Forms
  const [importConsumptionFile, setImportConsumptionFile] = useState<File | null>(null);
  const [importInventoryFile, setImportInventoryFile] = useState<File | null>(null);

  const handleConsumptionImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importConsumptionFile) return;
    try {
      const text = await importConsumptionFile.text();
      await importConsumptionMutation.mutateAsync(text);
      showToast("Consumption CSV imported", "success");
      setImportConsumptionFile(null);
    } catch (err: any) {
      showToast(err.response?.data?.error?.message || "Import failed", "error");
    }
  };

  const handleInventoryImport = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!importInventoryFile) return;
    try {
      const text = await importInventoryFile.text();
      await importInventoryMutation.mutateAsync(text);
      showToast("Inventory CSV imported", "success");
      setImportInventoryFile(null);
    } catch (err: any) {
      showToast(err.response?.data?.error?.message || "Import failed", "error");
    }
  };

  const loading = receiveMutation.isPending || adjustMutation.isPending || writeoffMutation.isPending || consumptionMutation.isPending || importConsumptionMutation.isPending || importInventoryMutation.isPending;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-txt flex items-center gap-2">
            <PackageSearch className="w-7 h-7 text-ai" />
            Data Entry
          </h1>
          <p className="text-muted text-sm">Record receipts, adjustments, consumption, and import bulk data</p>
        </div>
      </div>

      {/* Tabs */}
      <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as typeof activeTab)} className="space-y-6">
        <TabList className="bg-surface border border-hairline rounded-lg p-1 grid grid-cols-5">
          <Tab value="receive">Receive Batch</Tab>
          <Tab value="adjust">Adjust Batch</Tab>
          <Tab value="writeoff">Write Off Expired</Tab>
          <Tab value="consumption">Consumption</Tab>
          <Tab value="import">CSV Import</Tab>
        </TabList>

        <TabPanels>
          {/* Receive Batch */}
          <TabPanel value="receive" className="space-y-6">
            <Card className="p-6">
              <h2 className="font-semibold text-txt mb-4 flex items-center gap-2">
                <PackageSearch className="w-5 h-5 text-ai" />
                Receive New Batch
              </h2>
              <form onSubmit={handleReceiveSubmit} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Facility *</label>
                    <Select
                      value={String(receiveForm.facility_id)}
                      onChange={(e) => setReceiveForm({ ...receiveForm, facility_id: Number(e.target.value) })}
                      options={activeFacilities.map(f => ({ value: String(f.id), label: `${f.code} - ${f.name}` }))}
                      placeholder="Select facility"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Medicine *</label>
                    <Select
                      value={String(receiveForm.medicine_id)}
                      onChange={(e) => setReceiveForm({ ...receiveForm, medicine_id: Number(e.target.value) })}
                      options={activeMedicines.map(m => ({ value: String(m.id), label: `${m.code} - ${m.name}` }))}
                      placeholder="Select medicine"
                    />
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Batch Number *</label>
                    <Input
                      value={receiveForm.batch_no}
                      onChange={(e) => setReceiveForm({ ...receiveForm, batch_no: e.target.value })}
                      placeholder="e.g., AMOX-2026-001"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Manufacture Date *</label>
                    <Input
                      type="date"
                      value={receiveForm.manufacture_date}
                      onChange={(e) => setReceiveForm({ ...receiveForm, manufacture_date: e.target.value })}
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Expiry Date *</label>
                    <Input
                      type="date"
                      value={receiveForm.expiry_date}
                      onChange={(e) => setReceiveForm({ ...receiveForm, expiry_date: e.target.value })}
                      required
                    />
                  </div>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Quantity *</label>
                    <Input
                      type="number"
                      min="1"
                      value={receiveForm.qty}
                      onChange={(e) => setReceiveForm({ ...receiveForm, qty: Number(e.target.value) })}
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Unit Cost</label>
                    <Input
                      type="number"
                      step="0.01"
                      min="0"
                      value={receiveForm.unit_cost}
                      onChange={(e) => setReceiveForm({ ...receiveForm, unit_cost: e.target.value })}
                      placeholder="Auto-filled from medicine"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Received Date</label>
                    <Input
                      type="date"
                      value={receiveForm.received_date}
                      onChange={(e) => setReceiveForm({ ...receiveForm, received_date: e.target.value })}
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-txt mb-1">Note</label>
                  <Input
                    value={receiveForm.note}
                    onChange={(e) => setReceiveForm({ ...receiveForm, note: e.target.value })}
                    placeholder="Optional note"
                  />
                </div>
                <Button type="submit" disabled={loading} className="w-full sm:w-auto">
                  {receiveMutation.isPending ? (
                    <>
                      <svg className="animate-spin -ml-1 mr-2 h-5 w-5" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                      </svg>
                      Receiving…
                    </>
                  ) : (
                    <>
                      <Plus className="w-5 h-5 mr-2" />
                      Receive Batch
                    </>
                  )}
                </Button>
              </form>
            </Card>
          </TabPanel>

          {/* Adjust Batch */}
          <TabPanel value="adjust" className="space-y-6">
            <Card className="p-6">
              <h2 className="font-semibold text-txt mb-4 flex items-center gap-2">
                <Edit3 className="w-5 h-5 text-ai" />
                Adjust Batch Quantity
              </h2>
              <form onSubmit={handleAdjustSubmit} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-txt mb-1">Batch ID *</label>
                  <Input
                    type="number"
                    placeholder="Enter batch ID to load current quantity"
                    value={adjustForm.batch_id}
                    onChange={(e) => setAdjustForm({ ...adjustForm, batch_id: e.target.value })}
                  />
                </div>
                {selectedBatch && (
                  <div className="p-4 rounded-lg bg-ink border border-hairline">
                    <p className="font-medium text-txt mb-2">Current Batch Details</p>
                    <div className="grid grid-cols-2 gap-4 text-sm">
                      <div><span className="text-muted">Batch No:</span> <span className="font-mono">{selectedBatch.batch_no}</span></div>
                      <div><span className="text-muted">Medicine:</span> {selectedBatch.medicine_code}</div>
                      <div><span className="text-muted">Facility:</span> {selectedBatch.facility_code}</div>
                      <div><span className="text-muted">Current On-Hand:</span> <span className="font-bold text-xl text-ai">{formatNumber(selectedBatch.qty_on_hand)}</span></div>
                      <div><span className="text-muted">Expiry:</span> {new Date(selectedBatch.expiry_date).toLocaleDateString()}</div>
                      <div><span className="text-muted">Status:</span> <Badge variant={selectedBatch.status === "active" ? "success" : "warning"}>{selectedBatch.status}</Badge></div>
                    </div>
                  </div>
                )}
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Quantity Delta *</label>
                    <Input
                      type="number"
                      value={adjustForm.qty_delta}
                      onChange={(e) => setAdjustForm({ ...adjustForm, qty_delta: Number(e.target.value) })}
                      placeholder="e.g., +10 or -5"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Reason *</label>
                    <Input
                      value={adjustForm.reason}
                      onChange={(e) => setAdjustForm({ ...adjustForm, reason: e.target.value })}
                      placeholder="Reason for adjustment"
                      required
                    />
                  </div>
                </div>
                <Button type="submit" disabled={loading || !adjustForm.batch_id} className="w-full sm:w-auto">
                  {adjustMutation.isPending ? "Adjusting…" : "Adjust Batch"}
                </Button>
              </form>
            </Card>
          </TabPanel>

          {/* Write Off Expired */}
          <TabPanel value="writeoff" className="space-y-6">
            <Card className="p-6">
              <h2 className="font-semibold text-txt mb-4 flex items-center gap-2">
                <Trash2 className="w-5 h-5 text-risk-critical" />
                Write Off Expired Batches
              </h2>
              <p className="text-sm text-muted mb-4">Quarantine and write off expired batches. Select specific batches or write off all expired at a facility.</p>
              <form onSubmit={handleWriteoffSubmit} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Facility (optional)</label>
                    <Select
                      value={writeoffForm.facility_id ? String(writeoffForm.facility_id) : ""}
                      onChange={(e) => setWriteoffForm({ ...writeoffForm, facility_id: e.target.value ? Number(e.target.value) : "" })}
                      options={[{ value: "", label: "All Facilities" }, ...activeFacilities.map(f => ({ value: String(f.id), label: `${f.code} - ${f.name}` }))]}
                      placeholder="All Facilities"
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Batch IDs (optional)</label>
                    <Input
                      type="text"
                      placeholder="Comma-separated batch IDs (e.g., 1,2,3)"
                      value={writeoffForm.batch_ids.join(",")}
                      onChange={(e) => setWriteoffForm({ ...writeoffForm, batch_ids: e.target.value.split(",").map(s => Number(s.trim())).filter(n => !isNaN(n)) })}
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-txt mb-1">Note</label>
                  <Input
                    value={writeoffForm.note}
                    onChange={(e) => setWriteoffForm({ ...writeoffForm, note: e.target.value })}
                    placeholder="Reason for write-off"
                  />
                </div>
                <Button type="submit" disabled={loading} variant="outline" className="w-full sm:w-auto text-risk-critical border-risk-critical hover:bg-risk-critical/10">
                  {writeoffMutation.isPending ? "Writing off…" : "Write Off Expired"}
                </Button>
              </form>
            </Card>
          </TabPanel>

          {/* Consumption */}
          <TabPanel value="consumption" className="space-y-6">
            <Card className="p-6">
              <h2 className="font-semibold text-txt mb-4 flex items-center gap-2">
                <PackageSearch className="w-5 h-5 text-ai" />
                Record Daily Consumption
              </h2>
              <form onSubmit={handleConsumptionSubmit} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Facility *</label>
                    <Select
                      value={String(consumptionForm.facility_id)}
                      onChange={(e) => setConsumptionForm({ ...consumptionForm, facility_id: Number(e.target.value) })}
                      options={activeFacilities.map(f => ({ value: String(f.id), label: `${f.code} - ${f.name}` }))}
                      placeholder="Select facility"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Medicine *</label>
                    <Select
                      value={String(consumptionForm.medicine_id)}
                      onChange={(e) => setConsumptionForm({ ...consumptionForm, medicine_id: Number(e.target.value) })}
                      options={activeMedicines.map(m => ({ value: String(m.id), label: `${m.code} - ${m.name}` }))}
                      placeholder="Select medicine"
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Date *</label>
                    <Input
                      type="date"
                      value={consumptionForm.date}
                      onChange={(e) => setConsumptionForm({ ...consumptionForm, date: e.target.value })}
                      required
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">Qty Dispensed *</label>
                    <Input
                      type="number"
                      min="0"
                      value={consumptionForm.qty_dispensed}
                      onChange={(e) => setConsumptionForm({ ...consumptionForm, qty_dispensed: Number(e.target.value) })}
                      required
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-txt mb-1">Note</label>
                  <Input
                    value={consumptionForm.note}
                    onChange={(e) => setConsumptionForm({ ...consumptionForm, note: e.target.value })}
                    placeholder="Optional note"
                  />
                </div>
                <Button type="submit" disabled={loading} className="w-full sm:w-auto">
                  {consumptionMutation.isPending ? "Recording…" : "Record Consumption"}
                </Button>
              </form>
            </Card>
          </TabPanel>

          {/* CSV Import */}
          <TabPanel value="import" className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Consumption Import */}
              <Card className="p-6">
                <h2 className="font-semibold text-txt mb-4 flex items-center gap-2">
                  <FileText className="w-5 h-5 text-ai" />
                  Import Consumption CSV
                </h2>
                <p className="text-sm text-muted mb-4">Columns: facility_code, medicine_code, date, qty_dispensed</p>
                <form onSubmit={handleConsumptionImport} className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">CSV File</label>
                    <input
                      type="file"
                      accept=".csv"
                      onChange={(e) => setImportConsumptionFile(e.target.files?.[0] || null)}
                      className="w-full px-3 py-2 rounded-lg border border-hairline bg-ink text-txt file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-ai/10 file:text-ai hover:file:bg-ai/20"
                    />
                  </div>
                  {importConsumptionFile && (
                    <p className="text-sm text-ai flex items-center gap-2">
                      <CheckCircle className="w-4 h-4" />
                      Selected: {importConsumptionFile.name} ({formatNumber(importConsumptionFile.size)} bytes)
                    </p>
                  )}
                  <Button type="submit" disabled={loading || !importConsumptionFile} className="w-full sm:w-auto">
                    {importConsumptionMutation.isPending ? "Importing…" : "Import Consumption"}
                  </Button>
                </form>
                <div className="mt-4 p-3 rounded-lg bg-ink border border-hairline text-xs text-muted">
                  <p className="font-medium text-txt mb-1">Example format:</p>
                  <pre className="font-mono bg-raised p-2 rounded overflow-x-auto">
{`facility_code,medicine_code,date,qty_dispensed
F-A,MED-01,2026-12-10,5
F-B,MED-02,2026-12-10,3`}
                  </pre>
                </div>
              </Card>

              {/* Inventory Import */}
              <Card className="p-6">
                <h2 className="font-semibold text-txt mb-4 flex items-center gap-2">
                  <Upload className="w-5 h-5 text-ai" />
                  Import Inventory CSV
                </h2>
                <p className="text-sm text-muted mb-4">Columns: facility_code, medicine_code, batch_no, manufacture_date, expiry_date, qty_received, qty_on_hand, unit_cost, received_date, status</p>
                <form onSubmit={handleInventoryImport} className="space-y-4">
                  <div>
                    <label className="block text-sm font-medium text-txt mb-1">CSV File</label>
                    <input
                      type="file"
                      accept=".csv"
                      onChange={(e) => setImportInventoryFile(e.target.files?.[0] || null)}
                      className="w-full px-3 py-2 rounded-lg border border-hairline bg-ink text-txt file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-ai/10 file:text-ai hover:file:bg-ai/20"
                    />
                  </div>
                  {importInventoryFile && (
                    <p className="text-sm text-ai flex items-center gap-2">
                      <CheckCircle className="w-4 h-4" />
                      Selected: {importInventoryFile.name} ({formatNumber(importInventoryFile.size)} bytes)
                    </p>
                  )}
                  <Button type="submit" disabled={loading || !importInventoryFile} className="w-full sm:w-auto">
                    {importInventoryMutation.isPending ? "Importing…" : "Import Inventory"}
                  </Button>
                </form>
                <div className="mt-4 p-3 rounded-lg bg-ink border border-hairline text-xs text-muted">
                  <p className="font-medium text-txt mb-1">Example format:</p>
                  <pre className="font-mono bg-raised p-2 rounded overflow-x-auto">
{`facility_code,medicine_code,batch_no,manufacture_date,expiry_date,qty_received,qty_on_hand,unit_cost,received_date,status
F-A,MED-01,AMOX-001,2026-01-01,2027-01-01,100,100,120,2026-12-01,active`}
                  </pre>
                </div>
              </Card>
            </div>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </div>
  );
}

function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <div className={`bg-surface border border-hairline rounded-xl ${className}`}>{children}</div>;
}

function Badge({ children, variant = "info", className = "" }: any) {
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
}

function Input({ type = "text", placeholder, value, onChange, className = "", ...props }: any) {
  return (
    <input
      type={type}
      placeholder={placeholder}
      value={value}
      onChange={onChange}
      className={`w-full px-3 py-2 rounded-lg border border-hairline bg-ink text-txt placeholder:text-muted focus:outline-none focus:border-ai focus:ring-1 focus:ring-ai transition-colors min-h-[44px] ${className}`}
      {...props}
    />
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

function Button({ children, onClick, disabled, variant = "primary", size = "md", className = "", type = "button", ...props }: any) {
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
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`${base} ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}