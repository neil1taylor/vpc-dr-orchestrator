import { RadioButtonGroup, RadioButton } from "@carbon/react";
import { DR_TIERS } from "../../utils/constants";
import type { DRTier } from "../../types";

interface TierSelectorProps {
  value: DRTier;
  onChange: (tier: DRTier) => void;
}

export function TierSelector({ value, onChange }: TierSelectorProps) {
  return (
    <RadioButtonGroup
      legendText="DR Tier"
      name="tier"
      valueSelected={value}
      onChange={(val) => onChange(val as DRTier)}
    >
      {Object.entries(DR_TIERS).map(([key, tier]) => (
        <RadioButton
          key={key}
          labelText={`${tier.label} (RPO: ${tier.rpo}, RTO: ${tier.rto})`}
          value={key}
        />
      ))}
    </RadioButtonGroup>
  );
}
