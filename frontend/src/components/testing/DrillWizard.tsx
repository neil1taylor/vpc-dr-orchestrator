import { useState } from "react";
import {
  Button,
  Tile,
  InlineNotification,
  Checkbox,
  ProgressIndicator,
  ProgressStep,
  Tag,
  InlineLoading,
  Modal,
} from "@carbon/react";
import { useApplication } from "../../hooks/useApplications";
import {
  useStartDrill,
  useDrillStatus,
  useConfirmDrillStep,
  useCancelDrill,
} from "../../hooks/useTesting";

interface DrillWizardProps {
  applicationId: string;
  onComplete: (result: unknown) => void;
  onCancel: () => void;
}

const DRILL_STEPS = [
  "Select Application",
  "Pre-Drill Checklist",
  "Production Impact Warning",
  "Execute Drill",
  "Verify Services",
  "Cutback to Primary",
  "Results Summary",
];

export function DrillWizard({ applicationId, onComplete, onCancel }: DrillWizardProps) {
  const [currentStep, setCurrentStep] = useState(0);
  const [drillId, setDrillId] = useState<string | null>(null);
  const [showCancelModal, setShowCancelModal] = useState(false);

  // Pre-drill checklist state
  const [checklistItems, setChecklistItems] = useState({
    backupVerified: false,
    stakeholdersNotified: false,
    monitoringReady: false,
    rollbackPlanReviewed: false,
    maintenanceWindowConfirmed: false,
  });

  // Production impact acknowledgement
  const [impactAcknowledged, setImpactAcknowledged] = useState(false);
  const [confirmText, setConfirmText] = useState("");

  const { data: application } = useApplication(applicationId);
  const startDrill = useStartDrill();
  const { data: drillStatus } = useDrillStatus(drillId);
  const confirmStep = useConfirmDrillStep();
  const cancelDrill = useCancelDrill();

  const allChecklistComplete = Object.values(checklistItems).every(Boolean);

  const handleStartDrill = () => {
    startDrill.mutate(applicationId, {
      onSuccess: (result) => {
        setDrillId(result.id);
        setCurrentStep(3);
      },
    });
  };

  const handleConfirmStep = (step: string) => {
    if (!drillId) return;
    confirmStep.mutate(
      { drillId, step },
      {
        onSuccess: () => {
          if (step === "verify") setCurrentStep(5);
          if (step === "cutback") setCurrentStep(6);
        },
      },
    );
  };

  const handleCancelDrill = () => {
    if (drillId) {
      cancelDrill.mutate(drillId, {
        onSuccess: () => {
          setShowCancelModal(false);
          onCancel();
        },
      });
    } else {
      onCancel();
    }
  };

  const handleComplete = () => {
    onComplete(drillStatus);
  };

  const canProceed = () => {
    switch (currentStep) {
      case 0:
        return !!application;
      case 1:
        return allChecklistComplete;
      case 2:
        return impactAcknowledged && confirmText === "PROCEED";
      default:
        return false;
    }
  };

  const renderStepContent = () => {
    switch (currentStep) {
      case 0:
        return (
          <div>
            <h4 style={{ marginBottom: "1rem" }}>Step 1: Select Application</h4>
            {application ? (
              <Tile>
                <div
                  style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}
                >
                  <div>
                    <p style={{ fontWeight: 600, fontSize: "1.125rem" }}>{application.name}</p>
                    <p style={{ color: "var(--cds-text-secondary)", marginTop: "0.25rem" }}>
                      {application.source_region} &rarr; {application.target_region}
                    </p>
                  </div>
                  <div style={{ textAlign: "right" }}>
                    <Tag type="blue" size="md">
                      {application.tier}
                    </Tag>
                    <p
                      style={{
                        fontSize: "0.75rem",
                        color: "var(--cds-text-secondary)",
                        marginTop: "0.25rem",
                      }}
                    >
                      Confidence: {application.confidence_score}%
                    </p>
                  </div>
                </div>
              </Tile>
            ) : (
              <InlineLoading description="Loading application details..." />
            )}

            <InlineNotification
              kind="info"
              title="DR Drill"
              subtitle="A DR drill performs a real DNS cutover to the target region, verifies services, then cuts back to the primary region. This impacts production traffic."
              lowContrast
              hideCloseButton
              style={{ marginTop: "1rem" }}
            />
          </div>
        );

      case 1:
        return (
          <div>
            <h4 style={{ marginBottom: "1rem" }}>Step 2: Pre-Drill Checklist</h4>
            <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
              Confirm all items before proceeding with the drill.
            </p>
            <Tile style={{ padding: "1.5rem" }}>
              <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>
                <Checkbox
                  id="backup-verified"
                  labelText="Latest backup has been verified and is consistent"
                  checked={checklistItems.backupVerified}
                  onChange={(_: unknown, { checked }: { checked: boolean }) =>
                    setChecklistItems((prev) => ({ ...prev, backupVerified: checked }))
                  }
                />
                <Checkbox
                  id="stakeholders-notified"
                  labelText="All stakeholders and on-call engineers have been notified"
                  checked={checklistItems.stakeholdersNotified}
                  onChange={(_: unknown, { checked }: { checked: boolean }) =>
                    setChecklistItems((prev) => ({ ...prev, stakeholdersNotified: checked }))
                  }
                />
                <Checkbox
                  id="monitoring-ready"
                  labelText="Monitoring and alerting dashboards are open and accessible"
                  checked={checklistItems.monitoringReady}
                  onChange={(_: unknown, { checked }: { checked: boolean }) =>
                    setChecklistItems((prev) => ({ ...prev, monitoringReady: checked }))
                  }
                />
                <Checkbox
                  id="rollback-plan"
                  labelText="Rollback/cutback plan has been reviewed by the team"
                  checked={checklistItems.rollbackPlanReviewed}
                  onChange={(_: unknown, { checked }: { checked: boolean }) =>
                    setChecklistItems((prev) => ({ ...prev, rollbackPlanReviewed: checked }))
                  }
                />
                <Checkbox
                  id="maintenance-window"
                  labelText="Maintenance window has been confirmed and communicated"
                  checked={checklistItems.maintenanceWindowConfirmed}
                  onChange={(_: unknown, { checked }: { checked: boolean }) =>
                    setChecklistItems((prev) => ({ ...prev, maintenanceWindowConfirmed: checked }))
                  }
                />
              </div>
            </Tile>
          </div>
        );

      case 2:
        return (
          <div>
            <h4 style={{ marginBottom: "1rem" }}>Step 3: Production Impact Warning</h4>

            <InlineNotification
              kind="warning"
              title="PRODUCTION IMPACT"
              subtitle="This DR drill will perform a REAL DNS cutover. Production traffic will be redirected to the disaster recovery site. This is NOT a simulation."
              lowContrast
              hideCloseButton
              style={{ marginBottom: "1rem" }}
            />

            <InlineNotification
              kind="warning"
              title="Traffic Disruption Expected"
              subtitle={`Application "${application?.name}" will experience brief traffic disruption during DNS propagation. Depending on TTL settings, some clients may experience connectivity issues for up to 5 minutes.`}
              lowContrast
              hideCloseButton
              style={{ marginBottom: "1rem" }}
            />

            <InlineNotification
              kind="warning"
              title="Service Verification Required"
              subtitle="After cutover, you will need to manually verify that services are functioning correctly before the drill proceeds to cutback."
              lowContrast
              hideCloseButton
              style={{ marginBottom: "1rem" }}
            />

            <Tile style={{ padding: "1.5rem", border: "2px solid var(--cds-support-warning)" }}>
              <Checkbox
                id="impact-acknowledged"
                labelText="I understand that this drill will impact production traffic and I accept the risks"
                checked={impactAcknowledged}
                onChange={(_: unknown, { checked }: { checked: boolean }) =>
                  setImpactAcknowledged(checked)
                }
              />
              <div style={{ marginTop: "1rem" }}>
                <label
                  htmlFor="confirm-text"
                  style={{
                    display: "block",
                    fontSize: "0.875rem",
                    color: "var(--cds-text-secondary)",
                    marginBottom: "0.5rem",
                  }}
                >
                  Type <strong>PROCEED</strong> to confirm:
                </label>
                <input
                  id="confirm-text"
                  type="text"
                  value={confirmText}
                  onChange={(e) => setConfirmText(e.target.value)}
                  style={{
                    width: "200px",
                    padding: "0.5rem",
                    background: "var(--cds-field)",
                    border: "1px solid var(--cds-border-strong)",
                    color: "var(--cds-text-primary)",
                    borderRadius: "0",
                    fontFamily: "monospace",
                    fontSize: "1rem",
                  }}
                  placeholder="PROCEED"
                />
              </div>
            </Tile>
          </div>
        );

      case 3:
        return (
          <div>
            <h4 style={{ marginBottom: "1rem" }}>Step 4: Executing Drill</h4>

            {startDrill.isPending && (
              <Tile>
                <InlineLoading description="Initiating DR drill..." />
              </Tile>
            )}

            {startDrill.isError && (
              <InlineNotification
                kind="error"
                title="Drill Failed to Start"
                subtitle={(startDrill.error as Error)?.message || "An unexpected error occurred"}
                lowContrast
                hideCloseButton
                style={{ marginBottom: "1rem" }}
              />
            )}

            {drillStatus && (
              <Tile>
                <div style={{ marginBottom: "1rem" }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                    }}
                  >
                    <p style={{ fontWeight: 600 }}>DNS Cutover in Progress</p>
                    <Tag
                      type={
                        drillStatus.status === "running"
                          ? "blue"
                          : drillStatus.status === "failed"
                            ? "red"
                            : "green"
                      }
                      size="sm"
                    >
                      {drillStatus.status}
                    </Tag>
                  </div>
                  {drillStatus.dns_cutover_time_seconds != null && (
                    <p
                      style={{
                        color: "var(--cds-text-secondary)",
                        fontSize: "0.875rem",
                        marginTop: "0.5rem",
                      }}
                    >
                      DNS cutover completed in {drillStatus.dns_cutover_time_seconds}s
                    </p>
                  )}
                </div>

                {drillStatus.status === "running" && (
                  <InlineLoading description="Performing DNS cutover to target region..." />
                )}

                {(drillStatus.status === "verifying" ||
                  (drillStatus.status === "running" &&
                    drillStatus.dns_cutover_time_seconds != null)) && (
                  <Button
                    kind="primary"
                    size="sm"
                    onClick={() => {
                      handleConfirmStep("verify");
                      setCurrentStep(4);
                    }}
                    style={{ marginTop: "1rem" }}
                  >
                    Proceed to Verification
                  </Button>
                )}
              </Tile>
            )}
          </div>
        );

      case 4:
        return (
          <div>
            <h4 style={{ marginBottom: "1rem" }}>Step 5: Verify Services</h4>
            <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
              Traffic has been routed to the DR site. Verify that services are operating correctly.
            </p>

            <Tile style={{ marginBottom: "1rem" }}>
              <p style={{ fontWeight: 600, marginBottom: "0.5rem" }}>Verification Checklist</p>
              <ul
                style={{
                  paddingLeft: "1.5rem",
                  color: "var(--cds-text-secondary)",
                  fontSize: "0.875rem",
                }}
              >
                <li style={{ marginBottom: "0.25rem" }}>
                  Confirm application endpoints are responding
                </li>
                <li style={{ marginBottom: "0.25rem" }}>
                  Verify database connectivity and data consistency
                </li>
                <li style={{ marginBottom: "0.25rem" }}>
                  Check load balancer health checks are passing
                </li>
                <li style={{ marginBottom: "0.25rem" }}>
                  Validate authentication and authorization flows
                </li>
                <li style={{ marginBottom: "0.25rem" }}>Test critical user workflows end-to-end</li>
              </ul>
            </Tile>

            {drillStatus?.service_verification_passed != null && (
              <InlineNotification
                kind={drillStatus.service_verification_passed ? "success" : "error"}
                title={
                  drillStatus.service_verification_passed
                    ? "Verification Passed"
                    : "Verification Issues Detected"
                }
                subtitle={
                  drillStatus.service_verification_passed
                    ? "All automated checks passed successfully."
                    : "Some checks failed. Review the issues below before proceeding."
                }
                lowContrast
                hideCloseButton
                style={{ marginBottom: "1rem" }}
              />
            )}

            <div style={{ display: "flex", gap: "0.5rem" }}>
              <Button kind="primary" size="sm" onClick={() => setCurrentStep(5)}>
                Services Verified - Proceed to Cutback
              </Button>
              <Button kind="danger--tertiary" size="sm" onClick={() => setShowCancelModal(true)}>
                Abort Drill
              </Button>
            </div>
          </div>
        );

      case 5:
        return (
          <div>
            <h4 style={{ marginBottom: "1rem" }}>Step 6: Cutback to Primary</h4>
            <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
              Initiating DNS cutback to the primary region to restore normal operations.
            </p>

            {confirmStep.isPending && (
              <Tile>
                <InlineLoading description="Performing DNS cutback to primary region..." />
              </Tile>
            )}

            {drillStatus?.status === "cutting_back" && (
              <Tile>
                <InlineLoading description="DNS cutback in progress..." />
              </Tile>
            )}

            {drillStatus?.cutback_time_seconds != null && (
              <Tile>
                <p style={{ color: "var(--cds-support-success)" }}>
                  Cutback completed in {drillStatus.cutback_time_seconds}s
                </p>
              </Tile>
            )}

            <div style={{ display: "flex", gap: "0.5rem", marginTop: "1rem" }}>
              <Button
                kind="primary"
                size="sm"
                onClick={() => {
                  handleConfirmStep("cutback");
                }}
                disabled={confirmStep.isPending}
              >
                {confirmStep.isPending ? "Processing..." : "Initiate Cutback"}
              </Button>

              {drillStatus?.status === "completed" && (
                <Button kind="primary" size="sm" onClick={() => setCurrentStep(6)}>
                  View Results
                </Button>
              )}
            </div>
          </div>
        );

      case 6:
        return (
          <div>
            <h4 style={{ marginBottom: "1rem" }}>Step 7: Drill Results Summary</h4>

            {drillStatus && (
              <div>
                <Tile style={{ marginBottom: "1rem" }}>
                  <div
                    style={{
                      display: "flex",
                      justifyContent: "space-between",
                      alignItems: "center",
                      marginBottom: "1rem",
                    }}
                  >
                    <h5>Drill Outcome</h5>
                    <Tag type={drillStatus.status === "completed" ? "green" : "red"} size="md">
                      {drillStatus.status === "completed" ? "Successful" : "Failed"}
                    </Tag>
                  </div>

                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" }}>
                    <div>
                      <p style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                        DNS Cutover Time
                      </p>
                      <p style={{ fontWeight: 600 }}>
                        {drillStatus.dns_cutover_time_seconds != null
                          ? `${drillStatus.dns_cutover_time_seconds}s`
                          : "-"}
                      </p>
                    </div>
                    <div>
                      <p style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                        Service Verification
                      </p>
                      <p style={{ fontWeight: 600 }}>
                        {drillStatus.service_verification_passed != null
                          ? drillStatus.service_verification_passed
                            ? "Passed"
                            : "Failed"
                          : "-"}
                      </p>
                    </div>
                    <div>
                      <p style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                        Cutback Time
                      </p>
                      <p style={{ fontWeight: 600 }}>
                        {drillStatus.cutback_time_seconds != null
                          ? `${drillStatus.cutback_time_seconds}s`
                          : "-"}
                      </p>
                    </div>
                    <div>
                      <p style={{ fontSize: "0.75rem", color: "var(--cds-text-secondary)" }}>
                        Total Duration
                      </p>
                      <p style={{ fontWeight: 600 }}>
                        {drillStatus.total_duration_seconds != null
                          ? `${Math.round(drillStatus.total_duration_seconds / 60)} min`
                          : "-"}
                      </p>
                    </div>
                  </div>
                </Tile>

                {drillStatus.issues.length > 0 && (
                  <InlineNotification
                    kind="warning"
                    title="Issues Encountered"
                    subtitle={drillStatus.issues.join("; ")}
                    lowContrast
                    hideCloseButton
                    style={{ marginBottom: "1rem" }}
                  />
                )}

                <Button kind="primary" onClick={handleComplete}>
                  Close Drill
                </Button>
              </div>
            )}

            {!drillStatus && (
              <Tile>
                <p style={{ color: "var(--cds-text-secondary)" }}>No drill results available.</p>
                <Button kind="primary" style={{ marginTop: "1rem" }} onClick={handleComplete}>
                  Close
                </Button>
              </Tile>
            )}
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div>
      {/* Progress Indicator */}
      <div style={{ marginBottom: "2rem" }}>
        <ProgressIndicator currentIndex={currentStep} spaceEqually>
          {DRILL_STEPS.map((label, idx) => (
            <ProgressStep
              key={idx}
              label={label}
              complete={idx < currentStep}
              current={idx === currentStep}
            />
          ))}
        </ProgressIndicator>
      </div>

      {/* Step content */}
      <div style={{ marginBottom: "2rem" }}>{renderStepContent()}</div>

      {/* Navigation buttons (for steps 0-2 only; steps 3+ are action-driven) */}
      {currentStep < 3 && (
        <div style={{ display: "flex", justifyContent: "space-between" }}>
          <Button
            kind="secondary"
            onClick={() => {
              if (currentStep === 0) {
                onCancel();
              } else {
                setCurrentStep((prev) => prev - 1);
              }
            }}
          >
            {currentStep === 0 ? "Cancel" : "Back"}
          </Button>
          <Button
            kind={currentStep === 2 ? "danger" : "primary"}
            onClick={() => {
              if (currentStep === 2) {
                handleStartDrill();
              } else {
                setCurrentStep((prev) => prev + 1);
              }
            }}
            disabled={!canProceed()}
          >
            {currentStep === 2 ? "Start Drill" : "Next"}
          </Button>
        </div>
      )}

      {/* Cancel Drill Modal */}
      <Modal
        open={showCancelModal}
        onRequestClose={() => setShowCancelModal(false)}
        modalHeading="Abort DR Drill?"
        primaryButtonText="Abort Drill"
        secondaryButtonText="Continue Drill"
        danger
        onRequestSubmit={handleCancelDrill}
      >
        <p>
          Aborting the drill will initiate an immediate cutback to the primary region. This may
          cause additional traffic disruption.
        </p>
        <p style={{ marginTop: "1rem", fontWeight: 600 }}>
          Are you sure you want to abort the drill?
        </p>
      </Modal>
    </div>
  );
}
