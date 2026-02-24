import { describe, it, expect } from "vitest";
import { formatDate, formatCurrency } from "../utils/formatters";

describe("formatDate", () => {
  it("formats an ISO date string correctly", () => {
    const result = formatDate("2025-06-15T14:30:00Z");
    // The function uses en-US locale with short month, numeric day/year, and 2-digit time
    expect(result).toContain("Jun");
    expect(result).toContain("15");
    expect(result).toContain("2025");
  });

  it("formats another date correctly", () => {
    const result = formatDate("2024-12-25T00:00:00Z");
    expect(result).toContain("Dec");
    expect(result).toContain("25");
    expect(result).toContain("2024");
  });
});

describe("formatCurrency", () => {
  it("formats a typical amount as USD with no decimals", () => {
    const result = formatCurrency(1500);
    expect(result).toBe("$1,500");
  });

  it("formats 0 as $0", () => {
    const result = formatCurrency(0);
    expect(result).toBe("$0");
  });

  it("formats large numbers with comma separators", () => {
    const result = formatCurrency(1250000);
    expect(result).toBe("$1,250,000");
  });

  it("rounds decimal amounts to no decimals", () => {
    const result = formatCurrency(99.99);
    expect(result).toBe("$100");
  });

  it("formats small amounts correctly", () => {
    const result = formatCurrency(5);
    expect(result).toBe("$5");
  });
});
