import React from "react";
import { useParams, Link } from "react-router-dom";
import { usePairDetail } from "../api/hooks";
import { formatDays, formatINR } from "../lib/format";

export default function Detail() {
  const { facilityId, medicineId } = useParams<{ facilityId: string; medicineId: string }>();
  const { data, isLoading } = usePairDetail(Number(facilityId), Number(medicineId));

  if (isLoading) return <div className="p-4 text-muted">Loading detail...</div>;

  if (!data) {
    return (
      <div className="p-4 text-center">
        Pair not found.{" "}
        <Link to="/inventory" className="text-ai hover:underline">
          Back to Inventory
        </Link>
      </div>
    );
  }

  const onHandTotal = (data.batches ?? []).reduce((sum, b) => sum + b.qty_on_hand, 0);
  const expiredQty = (data.batches ?? [])
    .filter((b) => b.days_to_expiry < 0)
    .reduce((sum, b) => sum + b.qty_on_hand, 0);
  const unitCost = data.batches && data.batches.length > 0 ? data.batches[0].unit_cost : null;
  const riskClass = data.risk?.risk_class ?? "LOW";
  const drivers = data.risk?.drivers ?? [];

  return (
    <div className="p-4">
      <h2 className="mb-4">
        {data.facility_code} / {data.medicine_code}
      </h2>
      <p className="text-muted text-sm">
        {data.facility_name} • {data.medicine_name}
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-4">
        <div>
          <h4 className="font-medium mb-2">Stock Status</h4>
          <p>On Hand: {onHandTotal} {data.unit_label}</p>
          <p>Usable Stock: {data.risk?.usable_stock} {data.unit_label}</p>
          <p>Expired Quarantine: {expiredQty} {data.unit_label}</p>
          <p>
            Stockout Risk:{" "}
            <span
              className={
                riskClass === "CRITICAL"
                  ? "text-risk-critical"
                  : riskClass === "HIGH"
                  ? "text-risk-high"
                  : riskClass === "MEDIUM"
                  ? "text-risk-medium"
                  : "text-risk-low"
              }
            >
              {riskClass}
            </span>
          </p>
          <p>
            P50 Stockout:{" "}
            {data.risk?.p50_stockout_days !== null && data.risk?.p50_stockout_days !== undefined
              ? formatDays(data.risk.p50_stockout_days)
              : ">60 d"}
          </p>
          <p>Lead Time: {data.risk?.lead_time_eff_days} days</p>
        </div>
        <div>
          <h4 className="font-medium mb-2">Medicine</h4>
          <p>VED Class: {data.ved_class}</p>
          <p>Cold Chain: {data.cold_chain_required ? "Yes" : "No"}</p>
          <p>Unit Cost: {unitCost !== null ? formatINR(unitCost) : "—"}</p>
          <p>After-Redistribution Risk: {data.after_risk_class}</p>
        </div>
      </div>

      {data.batches && data.batches.length > 0 && (
        <div className="mt-4">
          <h4 className="font-medium mb-2">Batches</h4>
          <div className="overflow-x-auto">
            <table className="w-full text-sm border border-hairline rounded">
              <thead>
                <tr className="border-b border-hairline font-medium text-muted">
                  <th className="p-2 text-left">Batch No</th>
                  <th className="p-2 text-left">Expiry</th>
                  <th className="p-2 text-left">On Hand</th>
                  <th className="p-2 text-left">Days to Expiry</th>
                  <th className="p-2 text-left">Expiry Class</th>
                </tr>
              </thead>
              <tbody>
                {data.batches.slice(0, 8).map((b) => (
                  <tr key={b.batch_id} className="border-b border-hairline">
                    <td className="p-2">{b.batch_no}</td>
                    <td className="p-2">{b.expiry_date}</td>
                    <td className="p-2">{b.qty_on_hand}</td>
                    <td className="p-2">{b.days_to_expiry}d</td>
                    <td className="p-2">{b.expiry_class}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="mt-4">
        <p className="text-sm text-muted">
          Risk Drivers:{" "}
          {drivers.length > 0
            ? drivers.map((d) => `${d.label} (${d.measured_value} vs ${d.threshold})`).join("; ")
            : "None identified"}
        </p>
      </div>
    </div>
  );
}
