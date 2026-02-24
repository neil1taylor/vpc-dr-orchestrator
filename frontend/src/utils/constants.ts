export const DR_TIERS = {
  essential: { label: "Essential", rpo: "24h", rto: "4-8h", color: "gray" },
  business: { label: "Business", rpo: "1-4h", rto: "1-2h", color: "blue" },
  critical: { label: "Critical", rpo: "15-60 min", rto: "15-30 min", color: "purple" },
  always_on: { label: "Always On", rpo: "Near-zero", rto: "Minutes", color: "green" },
} as const;

export const REGIONS = [
  { name: "us-south", displayName: "Dallas" },
  { name: "us-east", displayName: "Washington DC" },
  { name: "eu-gb", displayName: "London" },
  { name: "eu-de", displayName: "Frankfurt" },
  { name: "jp-tok", displayName: "Tokyo" },
  { name: "au-syd", displayName: "Sydney" },
] as const;
