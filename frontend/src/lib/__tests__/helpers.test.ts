import { describe, expect, it } from "vitest";
import { cleanSimName, formatDays, formatINR, formatPct } from "../format";
import { formatIsoDate } from "../dates";
import { riskSeverityRank } from "../risk";

describe("format helpers", () => {
  it("formats INR and days cleanly", () => {
    expect(formatINR(1200)).toContain("1,200");
    expect(formatDays(null)).toBe(">60 d");
    expect(formatDays(3.84)).toBe("3.8 d");
    expect(formatPct(0.855)).toBe("85.5%");
    expect(cleanSimName("Hunsur CHC (simulated)")).toBe("Hunsur CHC");
  });

  it("formats ISO dates and risk ranks", () => {
    expect(formatIsoDate("2026-12-10")).toBe("10 Dec 2026");
    expect(formatIsoDate(null)).toBe("—");
    expect(riskSeverityRank("CRITICAL")).toBeGreaterThan(riskSeverityRank("HIGH"));
    expect(riskSeverityRank("HIGH")).toBeGreaterThan(riskSeverityRank("MEDIUM"));
  });
});
