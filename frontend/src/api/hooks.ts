import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "./client";
import type {
  AIResponse,
  BatchAdjustRequest,
  BatchReceiveRequest,
  ConsumptionUpsertRequest,
  ExpiryResponse,
  Facility,
  HeatmapResponse,
  ImportResult,
  InventoryListResponse,
  Medicine,
  MetaInfo,
  ModelQualityResponse,
  MutationResponse,
  NetworkResponse,
  PairDetailResponse,
  ProcurementResponse,
  PurchaseOrder,
  RedistributionResponse,
  RiskRow,
  ScenarioRequest,
  SimulationResponse,
  SummaryResponse,
  Supplier,
  TransferOrder,
  Vehicle,
  WriteOffExpiredRequest,
} from "./types";

export function useInvalidateIntel() {
  const qc = useQueryClient();
  return () => {
    qc.invalidateQueries({ queryKey: ["meta"] });
    qc.invalidateQueries({ queryKey: ["intel"] });
    qc.invalidateQueries({ queryKey: ["inventory"] });
    qc.invalidateQueries({ queryKey: ["transfers"] });
    qc.invalidateQueries({ queryKey: ["purchase-orders"] });
  };
}

export function useMeta() {
  return useQuery({
    queryKey: ["meta"],
    queryFn: () => apiFetch<MetaInfo>("/api/meta"),
    staleTime: 10_000,
  });
}

export function useFacilities() {
  return useQuery({
    queryKey: ["ref", "facilities"],
    queryFn: () => apiFetch<Facility[]>("/api/facilities"),
    staleTime: 60_000,
  });
}

export function useMedicines() {
  return useQuery({
    queryKey: ["ref", "medicines"],
    queryFn: () => apiFetch<Medicine[]>("/api/medicines"),
    staleTime: 60_000,
  });
}

export function useSuppliers() {
  return useQuery({
    queryKey: ["ref", "suppliers"],
    queryFn: () => apiFetch<Supplier[]>("/api/suppliers"),
    staleTime: 60_000,
  });
}

export function useVehicles() {
  return useQuery({
    queryKey: ["ref", "vehicles"],
    queryFn: () => apiFetch<Vehicle[]>("/api/vehicles"),
    staleTime: 60_000,
  });
}

export function useSummary() {
  return useQuery({
    queryKey: ["intel", "summary"],
    queryFn: () => apiFetch<SummaryResponse>("/api/intel/summary"),
  });
}

export function useHeatmap() {
  return useQuery({
    queryKey: ["intel", "heatmap"],
    queryFn: () => apiFetch<HeatmapResponse>("/api/intel/heatmap"),
  });
}

export const useIntelHeatmap = useHeatmap;

export function useRisks(params: {
  risk_class?: string;
  facility_id?: string;
  medicine_id?: string;
  ved?: string;
  sort_by?: string;
}) {
  const sp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v) sp.set(k, v);
  });
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return useQuery({
    queryKey: ["intel", "risks", params],
    queryFn: () => apiFetch<{ as_of_date: string; data_version: number; items: RiskRow[] }>(`/api/intel/risks${qs}`),
  });
}

export const useIntelRisks = useRisks;
export const useIntelRedistribution = useRedistribution;
export const useIntelProcurement = useProcurement;
export const useIntelExpiry = useExpiry;
export const useIntelSummary = useSummary;

export function useInventory(params: {
  facility_id?: string;
  medicine_id?: string;
  risk?: string;
  status?: string;
  search?: string;
  sort_by?: string;
  sort_dir?: string;
  page?: number;
  page_size?: number;
  include_batches?: boolean;
}) {
  const sp = new URLSearchParams();
  if (params.include_batches) sp.set("include_batches", "true");
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== "" && k !== "include_batches") sp.set(k, String(v));
  });
  return useQuery({
    queryKey: ["inventory", "list", params],
    queryFn: () => apiFetch<InventoryListResponse>(`/api/inventory?${sp.toString()}`),
  });
}

export const useInventoryList = useInventory;

export function usePairDetail(facilityId: number, medicineId: number) {
  return useQuery({
    queryKey: ["inventory", "detail", facilityId, medicineId],
    queryFn: () => apiFetch<PairDetailResponse>(`/api/inventory/${facilityId}/${medicineId}`),
    enabled: facilityId > 0 && medicineId > 0,
  });
}

export function useExpiry(params: { facility_id?: string; expiry_class?: string }) {
  const sp = new URLSearchParams();
  if (params.facility_id) sp.set("facility_id", params.facility_id);
  if (params.expiry_class) sp.set("expiry_class", params.expiry_class);
  const qs = sp.toString() ? `?${sp.toString()}` : "";
  return useQuery({
    queryKey: ["intel", "expiry", params],
    queryFn: () => apiFetch<ExpiryResponse>(`/api/intel/expiry${qs}`),
  });
}

export function useRedistribution() {
  return useQuery({
    queryKey: ["intel", "redistribution"],
    queryFn: () => apiFetch<RedistributionResponse>("/api/intel/redistribution"),
  });
}

export function useTransfers() {
  return useQuery({
    queryKey: ["transfers", "list"],
    queryFn: () => apiFetch<TransferOrder[]>("/api/transfers"),
  });
}

export function useProcurement() {
  return useQuery({
    queryKey: ["intel", "procurement"],
    queryFn: () => apiFetch<ProcurementResponse>("/api/intel/procurement"),
  });
}

export function usePurchaseOrders() {
  return useQuery({
    queryKey: ["purchase-orders", "list"],
    queryFn: () => apiFetch<PurchaseOrder[]>("/api/purchase-orders"),
  });
}

export function useNetwork(medicineId?: string) {
  const qs = medicineId ? `?medicine_id=${medicineId}` : "";
  return useQuery({
    queryKey: ["intel", "network", medicineId || "all"],
    queryFn: () => apiFetch<NetworkResponse>(`/api/intel/network${qs}`),
  });
}

export function useModelQuality() {
  return useQuery({
    queryKey: ["intel", "model-quality"],
    queryFn: () => apiFetch<ModelQualityResponse>("/api/intel/model-quality"),
  });
}

export function useSimulate() {
  return useMutation({
    mutationFn: (body: ScenarioRequest) =>
      apiFetch<SimulationResponse>("/api/simulate", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  });
}

export const useSimulation = useSimulate;

export function useExplainAI() {
  return useMutation({
    mutationFn: (body: { type: string; key?: string; scenario?: ScenarioRequest }) =>
      apiFetch<AIResponse>("/api/ai/explain", {
        method: "POST",
        body: JSON.stringify(body),
      }),
  });
}

export function useChatAI() {
  return useMutation({
    mutationFn: (messages: { role: "user" | "assistant"; content: string }[]) =>
      apiFetch<AIResponse>("/api/ai/chat", {
        method: "POST",
        body: JSON.stringify({ messages }),
      }),
  });
}

export function useImportCsv(kind: "consumption" | "inventory") {
  const invalidate = useInvalidateIntel();
  return useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return apiFetch<ImportResult>(`/api/import/${kind}`, {
        method: "POST",
        body: form,
      });
    },
    onSuccess: (res) => {
      if (res.status === "imported") invalidate();
    },
  });
}

export function useReceiveBatch() {
  const invalidate = useInvalidateIntel();
  return useMutation({
    mutationFn: (body: BatchReceiveRequest) =>
      apiFetch<MutationResponse>("/api/inventory/receive", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => invalidate(),
  });
}

export function useAdjustBatch() {
  const invalidate = useInvalidateIntel();
  return useMutation({
    mutationFn: (body: BatchAdjustRequest) =>
      apiFetch<MutationResponse>("/api/inventory/adjust", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => invalidate(),
  });
}

export function useWriteoffExpired() {
  const invalidate = useInvalidateIntel();
  return useMutation({
    mutationFn: (body: WriteOffExpiredRequest) =>
      apiFetch<MutationResponse>("/api/inventory/writeoff-expired", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => invalidate(),
  });
}

export function useUpsertConsumption() {
  const invalidate = useInvalidateIntel();
  return useMutation({
    mutationFn: (body: ConsumptionUpsertRequest) =>
      apiFetch<MutationResponse>("/api/consumption", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: () => invalidate(),
  });
}

export function useImportConsumption() {
  const invalidate = useInvalidateIntel();
  return useMutation({
    mutationFn: (text: string) =>
      apiFetch<ImportResult>("/api/import/consumption", {
        method: "POST",
        body: text,
        headers: { "Content-Type": "text/csv" },
      }),
    onSuccess: (res) => {
      if (res.status === "imported") invalidate();
    },
  });
}

export function useImportInventory() {
  const invalidate = useInvalidateIntel();
  return useMutation({
    mutationFn: (text: string) =>
      apiFetch<ImportResult>("/api/import/inventory", {
        method: "POST",
        body: text,
        headers: { "Content-Type": "text/csv" },
      }),
    onSuccess: (res) => {
      if (res.status === "imported") invalidate();
    },
  });
}
