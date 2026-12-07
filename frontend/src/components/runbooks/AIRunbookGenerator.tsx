import { useState } from "react";
import { Button, InlineLoading, Tile, Tag, InlineNotification } from "@carbon/react";
import { WatsonHealthAiResults, Checkmark, Close } from "@carbon/icons-react";
import { useAIGenerateRunbook } from "../../hooks/useDashboard";
import type { AIRunbookStep } from "../../types";

const ACTION_TAG_TYPE: Record<
  string,
  "blue" | "green" | "magenta" | "purple" | "teal" | "cyan" | "gray"
> = {
  dns_cutover: "blue",
  lb_activation: "cyan",
  health_check: "green",
  validate_snapshots: "green",
  restore_volumes: "magenta",
  provision_instances: "magenta",
  email_notification: "gray",
  slack_notification: "gray",
  wait: "teal",
  confirmation_gate: "purple",
};

interface AIRunbookGeneratorProps {
  applicationId: string;
  onGenerated: (steps: AIRunbookStep[]) => void;
}

export function AIRunbookGenerator({ applicationId, onGenerated }: AIRunbookGeneratorProps) {
  const [generatedSteps, setGeneratedSteps] = useState<AIRunbookStep[] | null>(null);
  const [source, setSource] = useState<string>("");
  const generateMutation = useAIGenerateRunbook();

  const handleGenerate = () => {
    setGeneratedSteps(null);
    generateMutation.mutate(applicationId, {
      onSuccess: (data) => {
        if (data.steps && data.steps.length > 0) {
          setGeneratedSteps(data.steps);
          setSource(data.source || "watsonx");
        }
      },
    });
  };

  const handleAccept = () => {
    if (generatedSteps) {
      onGenerated(generatedSteps);
      setGeneratedSteps(null);
    }
  };

  const handleDiscard = () => {
    setGeneratedSteps(null);
  };

  return (
    <div>
      {/* Generate button */}
      {!generatedSteps && (
        <div style={{ marginBottom: "1rem" }}>
          <Button
            kind="tertiary"
            size="sm"
            renderIcon={WatsonHealthAiResults}
            onClick={handleGenerate}
            disabled={generateMutation.isPending}
          >
            {generateMutation.isPending ? "Generating..." : "Generate with AI"}
          </Button>
        </div>
      )}

      {/* Loading state */}
      {generateMutation.isPending && (
        <div style={{ marginBottom: "1rem" }}>
          <InlineLoading description="Generating AI-powered runbook steps..." />
          <p
            style={{
              color: "var(--cds-text-secondary)",
              fontSize: "0.875rem",
              marginTop: "0.5rem",
            }}
          >
            Analyzing application topology and generating optimal recovery steps...
          </p>
        </div>
      )}

      {/* Error state */}
      {generateMutation.isError && (
        <InlineNotification
          kind="error"
          title="Generation failed"
          subtitle="Could not generate AI runbook. Please try again or add steps manually."
          lowContrast
          style={{ marginBottom: "1rem" }}
        />
      )}

      {/* Generated steps preview */}
      {generatedSteps && (
        <div>
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              marginBottom: "1rem",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <h5>AI-Generated Steps</h5>
              <Tag type="purple" size="sm">
                {source === "watsonx" ? "watsonx.ai" : "Template"}
              </Tag>
              <Tag type="gray" size="sm">
                {generatedSteps.length} steps
              </Tag>
            </div>
            <div style={{ display: "flex", gap: "0.5rem" }}>
              <Button kind="ghost" size="sm" renderIcon={Close} onClick={handleDiscard}>
                Discard
              </Button>
              <Button kind="primary" size="sm" renderIcon={Checkmark} onClick={handleAccept}>
                Accept Steps
              </Button>
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
            {generatedSteps.map((step, index) => (
              <Tile key={`ai-step-${index}`} style={{ padding: "0.75rem 1rem" }}>
                <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
                  <span
                    style={{
                      color: "var(--cds-text-secondary)",
                      fontWeight: 600,
                      minWidth: "1.5rem",
                    }}
                  >
                    {step.order || index + 1}
                  </span>
                  <div style={{ flex: 1 }}>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "0.5rem",
                        marginBottom: "0.25rem",
                      }}
                    >
                      <span style={{ fontWeight: 600 }}>{step.name}</span>
                      <Tag type={ACTION_TAG_TYPE[step.action] ?? "gray"} size="sm">
                        {step.action}
                      </Tag>
                    </div>
                    <p style={{ color: "var(--cds-text-secondary)", fontSize: "0.875rem" }}>
                      {step.description}
                    </p>
                  </div>
                </div>
              </Tile>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
