import { describe, expect, it } from "vitest";

import { formatCurrency, formatNumber, truncate } from "./formatters";

describe("formatters", () => {
  it("formatNumber renders dashes for missing values", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatNumber(undefined)).toBe("—");
    expect(formatNumber(NaN)).toBe("—");
  });

  it("formatNumber respects fraction digits", () => {
    expect(formatNumber(12.345, 1)).toMatch(/12\.3/);
  });

  it("formatCurrency renders USD by default", () => {
    expect(formatCurrency(1234.5)).toMatch(/\$1,234\.50/);
  });

  it("truncate appends an ellipsis after the limit", () => {
    expect(truncate("abcdef", 4)).toBe("abc…");
    expect(truncate("abc", 10)).toBe("abc");
  });
});
