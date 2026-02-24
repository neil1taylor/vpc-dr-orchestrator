import { describe, it, expect } from "vitest";
import { confidenceLabel, confidenceColor } from "../utils/confidence";

describe("confidenceLabel", () => {
  it("returns 'At Risk' for score 0", () => {
    expect(confidenceLabel(0)).toBe("At Risk");
  });

  it("returns 'At Risk' for score 24", () => {
    expect(confidenceLabel(24)).toBe("At Risk");
  });

  it("returns 'Needs Attention' for score 25", () => {
    expect(confidenceLabel(25)).toBe("Needs Attention");
  });

  it("returns 'Needs Attention' for score 49", () => {
    expect(confidenceLabel(49)).toBe("Needs Attention");
  });

  it("returns 'Fair' for score 50", () => {
    expect(confidenceLabel(50)).toBe("Fair");
  });

  it("returns 'Fair' for score 74", () => {
    expect(confidenceLabel(74)).toBe("Fair");
  });

  it("returns 'Good' for score 75", () => {
    expect(confidenceLabel(75)).toBe("Good");
  });

  it("returns 'Good' for score 89", () => {
    expect(confidenceLabel(89)).toBe("Good");
  });

  it("returns 'Excellent' for score 90", () => {
    expect(confidenceLabel(90)).toBe("Excellent");
  });

  it("returns 'Excellent' for score 100", () => {
    expect(confidenceLabel(100)).toBe("Excellent");
  });
});

describe("confidenceColor", () => {
  it("returns 'red' for score 0", () => {
    expect(confidenceColor(0)).toBe("red");
  });

  it("returns 'red' for score 24", () => {
    expect(confidenceColor(24)).toBe("red");
  });

  it("returns 'gray' for score 25", () => {
    expect(confidenceColor(25)).toBe("gray");
  });

  it("returns 'gray' for score 49", () => {
    expect(confidenceColor(49)).toBe("gray");
  });

  it("returns 'cyan' for score 50", () => {
    expect(confidenceColor(50)).toBe("cyan");
  });

  it("returns 'cyan' for score 74", () => {
    expect(confidenceColor(74)).toBe("cyan");
  });

  it("returns 'teal' for score 75", () => {
    expect(confidenceColor(75)).toBe("teal");
  });

  it("returns 'teal' for score 89", () => {
    expect(confidenceColor(89)).toBe("teal");
  });

  it("returns 'green' for score 90", () => {
    expect(confidenceColor(90)).toBe("green");
  });

  it("returns 'green' for score 100", () => {
    expect(confidenceColor(100)).toBe("green");
  });
});
