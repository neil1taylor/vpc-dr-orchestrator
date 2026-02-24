import {
  CheckmarkFilled,
  CircleDash,
  ErrorFilled,
  InProgress,
} from "@carbon/icons-react";
import { ProgressBar } from "@carbon/react";
import type { RecoveryEvent, RecoveryStatus } from "../../types";

interface RecoveryProgressProps {
  event: RecoveryEvent;
}

const RECOVERY_STEPS = [
  { name: "validate", pct: 5, label: "Validate configuration" },
  { name: "prepare_environment", pct: 15, label: "Prepare target environment" },
  { name: "restore_snapshots", pct: 35, label: "Restore storage snapshots" },
  { name: "provision_servers", pct: 55, label: "Provision virtual servers" },
  { name: "health_checks", pct: 70, label: "Run health checks" },
  { name: "dns_cutover", pct: 85, label: "DNS cutover" },
  { name: "finalize", pct: 100, label: "Finalize recovery" },
];

function getStepStatus(
  stepPct: number,
  currentPct: number,
  eventStatus: RecoveryStatus,
): "completed" | "current" | "pending" | "error" {
  if (eventStatus === "failed") {
    if (currentPct >= stepPct) return "completed";
    // The step where it failed
    const nextStep = RECOVERY_STEPS.find((s) => s.pct > currentPct);
    if (nextStep && nextStep.pct === stepPct) return "error";
    return "pending";
  }
  if (currentPct >= stepPct) return "completed";
  // Find the current step (first step whose pct > currentPct)
  const currentStep = RECOVERY_STEPS.find((s) => s.pct > currentPct);
  if (currentStep && currentStep.pct === stepPct) return "current";
  return "pending";
}

function StepIcon({ status }: { status: "completed" | "current" | "pending" | "error" }) {
  switch (status) {
    case "completed":
      return <CheckmarkFilled size={20} style={{ color: "var(--cds-support-success)" }} />;
    case "current":
      return <InProgress size={20} style={{ color: "var(--cds-interactive)" }} />;
    case "error":
      return <ErrorFilled size={20} style={{ color: "var(--cds-support-error)" }} />;
    default:
      return <CircleDash size={20} style={{ color: "var(--cds-text-disabled)" }} />;
  }
}

export function RecoveryProgress({ event }: RecoveryProgressProps) {
  return (
    <div>
      <ProgressBar
        label={event.narrative || "Recovery in progress..."}
        value={event.progress_pct}
        status={event.status === "failed" ? "error" : "active"}
      />

      <div style={{ marginTop: "1.5rem" }}>
        {RECOVERY_STEPS.map((step) => {
          const status = getStepStatus(step.pct, event.progress_pct, event.status);
          return (
            <div
              key={step.name}
              style={{
                display: "flex",
                alignItems: "center",
                gap: "0.75rem",
                padding: "0.5rem 0",
                borderBottom: "1px solid var(--cds-border-subtle)",
                opacity: status === "pending" ? 0.5 : 1,
              }}
            >
              <StepIcon status={status} />
              <span
                style={{
                  fontWeight: status === "current" ? 600 : 400,
                  color:
                    status === "error"
                      ? "var(--cds-support-error)"
                      : "var(--cds-text-primary)",
                }}
              >
                {step.label}
              </span>
            </div>
          );
        })}
      </div>

      {event.error_message && (
        <div
          style={{
            marginTop: "1rem",
            padding: "0.75rem",
            background: "var(--cds-notification-background-error)",
            borderLeft: "3px solid var(--cds-support-error)",
            color: "var(--cds-text-error)",
          }}
        >
          {event.error_message}
        </div>
      )}
    </div>
  );
}
