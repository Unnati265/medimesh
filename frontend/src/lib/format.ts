export function formatINR(amount: number, compact = false): string {
  if (compact && Math.abs(amount) >= 100000) {
    return `₹${(amount / 100000).toFixed(2)}L`;
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: amount % 1 === 0 ? 0 : 2,
  }).format(amount);
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-IN").format(value);
}

export function formatCurrency(value: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: value % 1 === 0 ? 0 : 2,
  }).format(value);
}

export function formatDays(days: number | null | undefined): string {
  if (days === null || days === undefined) return ">60 d";
  return `${days.toFixed(1)} d`;
}

export function formatPct(val: number, alreadyPercent = false): string {
  const num = alreadyPercent ? val : val * 100;
  return `${num.toFixed(1)}%`;
}

export function formatSignedPct(val: number, alreadyPercent = true): string {
  const num = alreadyPercent ? val : val * 100;
  const sign = num > 0 ? "+" : "";
  return `${sign}${num.toFixed(1)}%`;
}

export function cleanSimName(name: string): string {
  return name.replace(/\s*\(simulated\)\s*/gi, "").trim();
}
