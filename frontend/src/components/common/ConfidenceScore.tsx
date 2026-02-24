import { Tag } from "@carbon/react";
import { confidenceLabel, confidenceColor } from "../../utils/confidence";

interface ConfidenceScoreProps {
  score: number;
}

export function ConfidenceScore({ score }: ConfidenceScoreProps) {
  return (
    <Tag type={confidenceColor(score)} size="md">
      {score}% — {confidenceLabel(score)}
    </Tag>
  );
}
