type TagColor = "green" | "teal" | "cyan" | "red" | "gray";

export function confidenceLabel(score: number): string {
  if (score >= 90) return "Excellent";
  if (score >= 75) return "Good";
  if (score >= 50) return "Fair";
  if (score >= 25) return "Needs Attention";
  return "At Risk";
}

export function confidenceColor(score: number): TagColor {
  if (score >= 90) return "green";
  if (score >= 75) return "teal";
  if (score >= 50) return "cyan";
  if (score >= 25) return "gray";
  return "red";
}
