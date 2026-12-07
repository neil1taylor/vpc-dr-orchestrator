import { useState, useEffect, useCallback } from "react";
import {
  ProgressIndicator,
  ProgressStep,
  Button,
  InlineLoading,
  InlineNotification,
  Modal,
  Tile,
  Tag,
  Stack,
} from "@carbon/react";
import { ArrowRight, ArrowLeft, Checkmark } from "@carbon/icons-react";
import apiClient from "../../api/client";

interface FailbackStep {
  name: string;
  status: "pending" | "in_progress" | "completed" | "failed";
  narrative: string;
  pct: number;
  gate?: boolean;
}

interface FailbackStatusResponse {
  event_id: string;
  application_id: string;
  event_type: string;
  status: string;
  progress_pct: number;
  narrative: string;
  error_message: string | null;
  source_event_id: string | null;
  steps: FailbackStep[];
  created_at: string | null;
}

interface FailbackWizardProps {
  applicationId: string;
  recoveryEventId: string;
  onComplete: () => void;
}

const FAILBACK_STEPS = [
  {
    label: "Confirm Source",
    description:
      "Verify that the original source environment is healthy and ready to receive traffic.",
  },
  {
    label: "Reverse Replication",
    description: "Start replicating data from the current DR site back to the original source.",
  },
  {
    label: "Verify Sync",
    description: "Confirm that data synchronization between DR site and source is complete.",
  },
  {
    label: "Execute Failback",
    description: "Switch traffic and workloads back to the original source environment.",
  },
  {
    label: "Confirm Complete",
    description: "Verify that all services are running on the source and the failback is complete.",
  },
];

export function FailbackWizard({
  applicationId: _applicationId,
  recoveryEventId,
  onComplete,
}: FailbackWizardProps) {
  void _applicationId;
  const [currentStep, setCurrentStep] = useState(0);
  const [stepStatuses, setStepStatuses] = useState<FailbackStep[]>(
    FAILBACK_STEPS.map((s, idx) => ({
      name: s.label,
      status: "pending",
      narrative: "",
      pct: idx * 20,
    })),
  );
  const [executing, setExecuting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [confirmModalOpen, setConfirmModalOpen] = useState(false);
  const [cancelModalOpen, setCancelModalOpen] = useState(false);
  const [pollingEnabled, setPollingEnabled] = useState(false);

  const pollStatus = useCallback(async () => {
    try {
      const response = await apiClient.get<FailbackStatusResponse>(
        `/recovery/${recoveryEventId}/failback/status`,
      );

      const steps = response.data.steps;
      setStepStatuses(steps);

      // Derive current step from the steps array: find the first non-completed step,
      // or default to the last step if all are completed.
      const activeIdx = steps.findIndex((s) => s.status !== "completed");
      const derivedStep = activeIdx === -1 ? steps.length - 1 : activeIdx;
      setCurrentStep(derivedStep);

      const currentStepData = steps[derivedStep];
      if (currentStepData?.status !== "in_progress") {
        setPollingEnabled(false);
        setExecuting(false);
      }
    } catch {
      // Polling failures are silently ignored; the user can retry manually
    }
  }, [recoveryEventId]);

  useEffect(() => {
    if (!pollingEnabled) return;
    const interval = setInterval(pollStatus, 3000);
    return () => clearInterval(interval);
  }, [pollingEnabled, pollStatus]);

  const executeStep = async () => {
    setExecuting(true);
    setError(null);
    setConfirmModalOpen(false);

    try {
      // Update local state to show in-progress
      setStepStatuses((prev) =>
        prev.map((s, idx) =>
          idx === currentStep ? { ...s, status: "in_progress", narrative: "Executing..." } : s,
        ),
      );

      await apiClient.post(`/recovery/${recoveryEventId}/failback/step`, { step: currentStep });

      setPollingEnabled(true);

      // Optimistically update on success after a brief wait
      setTimeout(async () => {
        await pollStatus();
      }, 1000);
    } catch (err) {
      setExecuting(false);
      setStepStatuses((prev) =>
        prev.map((s, idx) =>
          idx === currentStep ? { ...s, status: "failed", narrative: "Step execution failed" } : s,
        ),
      );
      setError(
        err instanceof Error
          ? err.message
          : `Failed to execute step: ${FAILBACK_STEPS[currentStep]?.label ?? "Unknown"}`,
      );
    }
  };

  const handleNext = () => {
    if (currentStep < FAILBACK_STEPS.length - 1) {
      setCurrentStep(currentStep + 1);
    }
  };

  const handleBack = () => {
    if (currentStep > 0) {
      setCurrentStep(currentStep - 1);
    }
  };

  const handleStepAction = () => {
    // For the execute failback step, show a confirmation modal
    if (currentStep === 3) {
      setConfirmModalOpen(true);
    } else {
      executeStep();
    }
  };

  const handleComplete = () => {
    onComplete();
  };

  const isStepCompleted = (idx: number) => stepStatuses[idx]?.status === "completed";
  const isStepFailed = (idx: number) => stepStatuses[idx]?.status === "failed";
  const isStepInProgress = (idx: number) => stepStatuses[idx]?.status === "in_progress";
  const allStepsCompleted = stepStatuses.every((s) => s.status === "completed");
  const canExecuteCurrentStep =
    !executing &&
    !isStepCompleted(currentStep) &&
    !isStepInProgress(currentStep) &&
    (currentStep === 0 || isStepCompleted(currentStep - 1));

  const stepActionLabel = () => {
    if (isStepInProgress(currentStep)) return "Executing...";
    if (isStepCompleted(currentStep)) return "Completed";
    switch (currentStep) {
      case 0:
        return "Confirm Source Ready";
      case 1:
        return "Start Reverse Replication";
      case 2:
        return "Verify Data Sync";
      case 3:
        return "Execute Failback";
      case 4:
        return "Confirm Complete";
      default:
        return "Execute";
    }
  };

  return (
    <div style={{ maxWidth: "800px" }}>
      <Stack gap={6}>
        <div>
          <h4>Failback Wizard</h4>
          <p style={{ color: "var(--cds-text-secondary)", marginTop: "0.25rem" }}>
            Safely return workloads to the original source environment after a DR event.
          </p>
        </div>

        <ProgressIndicator currentIndex={currentStep} spaceEqually>
          {FAILBACK_STEPS.map((step, idx) => (
            <ProgressStep
              key={idx}
              label={step.label}
              complete={isStepCompleted(idx)}
              invalid={isStepFailed(idx)}
              current={idx === currentStep}
            />
          ))}
        </ProgressIndicator>

        {/* Current Step Detail */}
        <Tile>
          <div style={{ padding: "0.5rem" }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                marginBottom: "0.5rem",
              }}
            >
              <h5>
                Step {currentStep + 1}: {FAILBACK_STEPS[currentStep]?.label}
              </h5>
              {isStepCompleted(currentStep) && (
                <Tag type="green" size="sm">
                  Completed
                </Tag>
              )}
              {isStepFailed(currentStep) && (
                <Tag type="red" size="sm">
                  Failed
                </Tag>
              )}
              {isStepInProgress(currentStep) && (
                <Tag type="blue" size="sm">
                  In Progress
                </Tag>
              )}
            </div>
            <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
              {FAILBACK_STEPS[currentStep]?.description}
            </p>

            {stepStatuses[currentStep]?.narrative && (
              <p style={{ fontSize: "0.875rem", marginBottom: "0.5rem" }}>
                {stepStatuses[currentStep]?.narrative}
              </p>
            )}

            {isStepInProgress(currentStep) && (
              <InlineLoading
                description={`${FAILBACK_STEPS[currentStep]?.label ?? "Processing"}...`}
              />
            )}
          </div>
        </Tile>

        {error && (
          <InlineNotification
            kind="error"
            title="Error"
            subtitle={error}
            lowContrast
            onCloseButtonClick={() => setError(null)}
          />
        )}

        {allStepsCompleted && (
          <InlineNotification
            kind="success"
            title="Failback complete"
            subtitle="All workloads have been successfully returned to the source environment."
            lowContrast
          />
        )}

        {/* Actions */}
        <div style={{ display: "flex", justifyContent: "space-between" }}>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            <Button
              kind="secondary"
              renderIcon={ArrowLeft}
              onClick={handleBack}
              disabled={currentStep === 0 || executing}
            >
              Back
            </Button>
            <Button
              kind="ghost"
              onClick={() => setCancelModalOpen(true)}
              disabled={executing || allStepsCompleted}
            >
              Cancel
            </Button>
          </div>
          <div style={{ display: "flex", gap: "0.5rem" }}>
            {!allStepsCompleted && (
              <Button onClick={handleStepAction} disabled={!canExecuteCurrentStep}>
                {stepActionLabel()}
              </Button>
            )}
            {isStepCompleted(currentStep) && currentStep < FAILBACK_STEPS.length - 1 && (
              <Button renderIcon={ArrowRight} onClick={handleNext}>
                Next
              </Button>
            )}
            {allStepsCompleted && (
              <Button renderIcon={Checkmark} onClick={handleComplete}>
                Done
              </Button>
            )}
          </div>
        </div>
      </Stack>

      {/* Failback Execution Confirmation */}
      <Modal
        open={confirmModalOpen}
        danger
        modalHeading="Confirm Failback Execution"
        primaryButtonText="Execute Failback"
        secondaryButtonText="Cancel"
        onRequestSubmit={executeStep}
        onRequestClose={() => setConfirmModalOpen(false)}
      >
        <p>
          You are about to execute the failback operation. This will switch traffic and workloads
          back to the original source environment. This action will cause a brief service
          interruption.
        </p>
        <p style={{ marginTop: "1rem", fontWeight: 600 }}>Are you sure you want to proceed?</p>
      </Modal>

      {/* Cancel Confirmation */}
      <Modal
        open={cancelModalOpen}
        danger
        modalHeading="Cancel Failback"
        primaryButtonText="Yes, Cancel"
        secondaryButtonText="Continue Failback"
        onRequestSubmit={() => {
          setCancelModalOpen(false);
          onComplete();
        }}
        onRequestClose={() => setCancelModalOpen(false)}
      >
        <p>
          Are you sure you want to cancel the failback process? Any steps already completed will
          remain in effect, but the failback will not be finalized.
        </p>
      </Modal>
    </div>
  );
}
