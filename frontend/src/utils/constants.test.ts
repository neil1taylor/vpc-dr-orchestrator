import { describe, it, expect } from "vitest";
import { DR_TIERS, REGIONS } from "../utils/constants";

describe("DR_TIERS", () => {
  it("has exactly 4 tier entries", () => {
    const keys = Object.keys(DR_TIERS);
    expect(keys).toHaveLength(4);
  });

  it("contains essential, business, critical, and always_on keys", () => {
    expect(DR_TIERS).toHaveProperty("essential");
    expect(DR_TIERS).toHaveProperty("business");
    expect(DR_TIERS).toHaveProperty("critical");
    expect(DR_TIERS).toHaveProperty("always_on");
  });

  it("each tier has label, rpo, rto, and color", () => {
    for (const key of Object.keys(DR_TIERS)) {
      const tier = DR_TIERS[key as keyof typeof DR_TIERS];
      expect(tier).toHaveProperty("label");
      expect(tier).toHaveProperty("rpo");
      expect(tier).toHaveProperty("rto");
      expect(tier).toHaveProperty("color");
      expect(typeof tier.label).toBe("string");
      expect(typeof tier.rpo).toBe("string");
      expect(typeof tier.rto).toBe("string");
      expect(typeof tier.color).toBe("string");
    }
  });

  it("essential tier has correct values", () => {
    expect(DR_TIERS.essential).toEqual({
      label: "Essential",
      rpo: "24h",
      rto: "4-8h",
      color: "gray",
    });
  });

  it("business tier has correct values", () => {
    expect(DR_TIERS.business).toEqual({
      label: "Business",
      rpo: "1-4h",
      rto: "1-2h",
      color: "blue",
    });
  });

  it("critical tier has correct values", () => {
    expect(DR_TIERS.critical).toEqual({
      label: "Critical",
      rpo: "15-60 min",
      rto: "15-30 min",
      color: "purple",
    });
  });

  it("always_on tier has correct values", () => {
    expect(DR_TIERS.always_on).toEqual({
      label: "Always On",
      rpo: "Near-zero",
      rto: "Minutes",
      color: "green",
    });
  });
});

describe("REGIONS", () => {
  it("has exactly 6 region entries", () => {
    expect(REGIONS).toHaveLength(6);
  });

  it("each region has name and displayName", () => {
    for (const region of REGIONS) {
      expect(region).toHaveProperty("name");
      expect(region).toHaveProperty("displayName");
      expect(typeof region.name).toBe("string");
      expect(typeof region.displayName).toBe("string");
    }
  });

  it("contains expected region names", () => {
    const names = REGIONS.map((r) => r.name);
    expect(names).toContain("us-south");
    expect(names).toContain("us-east");
    expect(names).toContain("eu-gb");
    expect(names).toContain("eu-de");
    expect(names).toContain("jp-tok");
    expect(names).toContain("au-syd");
  });

  it("contains expected display names", () => {
    const displayNames = REGIONS.map((r) => r.displayName);
    expect(displayNames).toContain("Dallas");
    expect(displayNames).toContain("Washington DC");
    expect(displayNames).toContain("London");
    expect(displayNames).toContain("Frankfurt");
    expect(displayNames).toContain("Tokyo");
    expect(displayNames).toContain("Sydney");
  });
});
