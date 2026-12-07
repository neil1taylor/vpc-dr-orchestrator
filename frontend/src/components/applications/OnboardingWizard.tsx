import { useState } from "react";
import {
  ProgressIndicator,
  ProgressStep,
  TextInput,
  TextArea,
  Button,
  Tile,
  Tag,
  Grid,
  Column,
  Select,
  SelectItem,
  InlineLoading,
  Checkbox,
} from "@carbon/react";
import { ArrowRight, ArrowLeft, Checkmark } from "@carbon/icons-react";
import { useCreateApplication } from "../../hooks/useApplications";
import { useAssignResources } from "../../hooks/useResources";
import { useAccounts, useRegions } from "../../hooks/useSettings";
import { useStartScan, useScanStatus } from "../../hooks/useDiscovery";
import { discoveryApi } from "../../api/discovery";
import { DR_TIERS, REGIONS } from "../../utils/constants";
import type { DRTier } from "../../types";

interface OnboardingWizardProps {
  onComplete: (appId: string) => void;
  onCancel: () => void;
}

const TIER_DESCRIPTIONS: Record<DRTier, string> = {
  essential:
    "For non-critical workloads. Daily snapshots with 24-hour recovery point. No pre-provisioned infrastructure.",
  business:
    "For business applications. Snapshots every 4 hours with 1-2 hour recovery. VPC networking pre-provisioned.",
  critical:
    "For mission-critical systems. Frequent snapshots with 15-30 minute recovery. Full standby infrastructure.",
  always_on:
    "For zero-downtime requirements. Near-real-time replication with minutes to recover. Fully running standby.",
};

export function OnboardingWizard({ onComplete, onCancel }: OnboardingWizardProps) {
  const [step, setStep] = useState(0);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [tier, setTier] = useState<DRTier>("essential");
  const [accountId, setAccountId] = useState("");
  const [sourceRegion, setSourceRegion] = useState("");
  const [targetRegion, setTargetRegion] = useState("");
  const [scanId, setScanId] = useState<string | null>(null);
  const [selectedResourceIds, setSelectedResourceIds] = useState<Set<string>>(new Set());
  const [suggestedGroups, setSuggestedGroups] = useState<
    Array<{ name: string; resource_ids: string[] }>
  >([]);
  const [groupingsLoaded, setGroupingsLoaded] = useState(false);

  const { data: accounts } = useAccounts();
  const { data: regions } = useRegions();
  const startScan = useStartScan();
  const { data: scanData } = useScanStatus(scanId);
  const createApp = useCreateApplication();
  const assignResources = useAssignResources();

  const isScanning = scanData?.status === "running" || startScan.isPending;
  const resources = scanData?.resources ?? [];
  const regionOptions =
    regions ??
    REGIONS.map((r) => ({ name: r.name, display_name: r.displayName, status: "available" }));

  const handleScan = () => {
    if (!accountId || !sourceRegion) return;
    startScan.mutate(
      { accountId, region: sourceRegion },
      { onSuccess: (data) => setScanId(data.scan_id) },
    );
  };

  const toggleResource = (id: string) => {
    setSelectedResourceIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleComplete = () => {
    createApp.mutate(
      {
        name,
        description,
        tier,
        source_region: sourceRegion,
        target_region: targetRegion,
        account_id: accountId,
      },
      {
        onSuccess: (app) => {
          // Assign selected resources to the newly created application
          if (selectedResourceIds.size > 0) {
            assignResources.mutate(
              { appId: app.id, resourceIds: Array.from(selectedResourceIds) },
              { onSuccess: () => onComplete(app.id), onError: () => onComplete(app.id) },
            );
          } else {
            onComplete(app.id);
          }
        },
      },
    );
  };

  const canNext = () => {
    switch (step) {
      case 0:
        return name.trim().length > 0;
      case 1:
        return true;
      case 2:
        return accountId && sourceRegion;
      case 3:
        return selectedResourceIds.size > 0;
      case 4:
        return targetRegion && targetRegion !== sourceRegion;
      default:
        return true;
    }
  };

  return (
    <div style={{ maxWidth: "800px" }}>
      <ProgressIndicator currentIndex={step} spaceEqually style={{ marginBottom: "2rem" }}>
        <ProgressStep label="Name" />
        <ProgressStep label="Impact" />
        <ProgressStep label="Discover" />
        <ProgressStep label="Review" />
        <ProgressStep label="Target" />
        <ProgressStep label="Confirm" />
      </ProgressIndicator>

      {/* Step 0: Name your app */}
      {step === 0 && (
        <div>
          <h3 style={{ marginBottom: "1rem" }}>Name your application</h3>
          <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1.5rem" }}>
            Give your application a name that your team will recognize.
          </p>
          <TextInput
            id="app-name"
            labelText="Application name"
            placeholder="e.g., Production Web App"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <TextArea
            id="app-description"
            labelText="Description (optional)"
            placeholder="What does this application do?"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            style={{ marginTop: "1rem" }}
          />
        </div>
      )}

      {/* Step 1: What happens if it goes down? */}
      {step === 1 && (
        <div>
          <h3 style={{ marginBottom: "1rem" }}>What happens if it goes down?</h3>
          <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1.5rem" }}>
            This helps us recommend the right protection level for your application.
          </p>
          <Grid narrow>
            {(Object.entries(DR_TIERS) as [DRTier, (typeof DR_TIERS)[DRTier]][]).map(
              ([key, info]) => (
                <Column key={key} lg={8} md={4} sm={4}>
                  <Tile
                    style={{
                      marginBottom: "0.5rem",
                      cursor: "pointer",
                      border:
                        tier === key ? "2px solid var(--cds-interactive)" : "2px solid transparent",
                      padding: "1rem",
                    }}
                    onClick={() => setTier(key)}
                  >
                    <div
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                      }}
                    >
                      <h4>{info.label}</h4>
                      {tier === key && <Checkmark size={20} />}
                    </div>
                    <p
                      style={{
                        color: "var(--cds-text-secondary)",
                        fontSize: "0.875rem",
                        margin: "0.5rem 0",
                      }}
                    >
                      {TIER_DESCRIPTIONS[key]}
                    </p>
                    <div style={{ display: "flex", gap: "0.5rem" }}>
                      <Tag type="gray" size="sm">
                        RPO: {info.rpo}
                      </Tag>
                      <Tag type="gray" size="sm">
                        RTO: {info.rto}
                      </Tag>
                    </div>
                  </Tile>
                </Column>
              ),
            )}
          </Grid>
        </div>
      )}

      {/* Step 2: Let us find it */}
      {step === 2 && (
        <div>
          <h3 style={{ marginBottom: "1rem" }}>Let us find your infrastructure</h3>
          <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1.5rem" }}>
            Select your account and region to discover your VPC resources.
          </p>
          <div
            style={{ display: "flex", gap: "1rem", alignItems: "flex-end", marginBottom: "1rem" }}
          >
            <Select
              id="wiz-account"
              labelText="Account"
              value={accountId}
              onChange={(e: React.ChangeEvent<HTMLSelectElement>) => setAccountId(e.target.value)}
            >
              <SelectItem value="" text="Select account..." />
              {accounts?.map((a) => (
                <SelectItem key={a.id} value={a.id} text={a.name} />
              ))}
            </Select>
            <Select
              id="wiz-region"
              labelText="Source Region"
              value={sourceRegion}
              onChange={(e: React.ChangeEvent<HTMLSelectElement>) =>
                setSourceRegion(e.target.value)
              }
            >
              <SelectItem value="" text="Select region..." />
              {regionOptions.map((r) => (
                <SelectItem key={r.name} value={r.name} text={r.display_name} />
              ))}
            </Select>
            <Button
              onClick={handleScan}
              disabled={!accountId || !sourceRegion || isScanning}
              size="md"
            >
              Scan
            </Button>
          </div>
          {isScanning && <InlineLoading description="Scanning VPC resources..." />}
          {scanData?.status === "completed" && (
            <p style={{ color: "var(--cds-text-secondary)" }}>
              Found {resources.length} resources. Click Next to review and select.
            </p>
          )}
        </div>
      )}

      {/* Step 3: Does this look right? */}
      {step === 3 && (
        <div>
          <h3 style={{ marginBottom: "1rem" }}>Does this look right?</h3>
          <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1rem" }}>
            Select the resources that belong to "{name}". {selectedResourceIds.size} selected.
          </p>
          {/* AI Grouping Suggestions */}
          {!groupingsLoaded && resources.length > 0 && (
            <Button
              kind="ghost"
              size="sm"
              style={{ marginBottom: "1rem" }}
              onClick={async () => {
                try {
                  const result = await discoveryApi.suggestGroupings(accountId, sourceRegion);
                  setSuggestedGroups(result.suggestions ?? []);
                  setGroupingsLoaded(true);
                } catch {
                  setGroupingsLoaded(true);
                }
              }}
            >
              Suggest groupings with AI
            </Button>
          )}
          {suggestedGroups.length > 0 && (
            <div style={{ marginBottom: "1rem" }}>
              <p
                style={{
                  fontSize: "0.875rem",
                  color: "var(--cds-text-secondary)",
                  marginBottom: "0.5rem",
                }}
              >
                AI-suggested groups:
              </p>
              <div style={{ display: "flex", gap: "0.5rem", flexWrap: "wrap" }}>
                {suggestedGroups.map((g) => (
                  <Tag
                    key={g.name}
                    type="blue"
                    style={{ cursor: "pointer" }}
                    onClick={() => {
                      setSelectedResourceIds((prev) => {
                        const next = new Set(prev);
                        g.resource_ids.forEach((id) => next.add(id));
                        return next;
                      });
                    }}
                  >
                    {g.name} ({g.resource_ids.length})
                  </Tag>
                ))}
              </div>
            </div>
          )}
          <div style={{ maxHeight: "400px", overflow: "auto" }}>
            {resources.map((r) => (
              <Tile key={r.id} style={{ marginBottom: "0.25rem", padding: "0.5rem" }}>
                <Checkbox
                  id={`res-${r.id}`}
                  labelText={`${r.name} (${r.resource_type})`}
                  checked={selectedResourceIds.has(r.id)}
                  onChange={() => toggleResource(r.id)}
                />
              </Tile>
            ))}
          </div>
        </div>
      )}

      {/* Step 4: Where should we recover to? */}
      {step === 4 && (
        <div>
          <h3 style={{ marginBottom: "1rem" }}>Where should we recover to?</h3>
          <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1.5rem" }}>
            Choose a target region for disaster recovery.
          </p>
          <Select
            id="wiz-target"
            labelText="Target Region"
            value={targetRegion}
            onChange={(e: React.ChangeEvent<HTMLSelectElement>) => setTargetRegion(e.target.value)}
          >
            <SelectItem value="" text="Select target region..." />
            {regionOptions
              .filter((r) => r.name !== sourceRegion)
              .map((r) => (
                <SelectItem key={r.name} value={r.name} text={r.display_name} />
              ))}
          </Select>
        </div>
      )}

      {/* Step 5: You're protected */}
      {step === 5 && (
        <div style={{ textAlign: "center" }}>
          <Checkmark
            size={48}
            style={{ color: "var(--cds-support-success)", marginBottom: "1rem" }}
          />
          <h3 style={{ marginBottom: "1rem" }}>You're protected!</h3>
          <p style={{ color: "var(--cds-text-secondary)", marginBottom: "1.5rem" }}>
            "{name}" will be protected with {DR_TIERS[tier].label} tier (RPO: {DR_TIERS[tier].rpo},
            RTO: {DR_TIERS[tier].rto}).
            {selectedResourceIds.size} resources from{" "}
            {REGIONS.find((r) => r.name === sourceRegion)?.displayName ?? sourceRegion} will be
            recoverable to{" "}
            {REGIONS.find((r) => r.name === targetRegion)?.displayName ?? targetRegion}.
          </p>
          <Button onClick={handleComplete} disabled={createApp.isPending}>
            {createApp.isPending ? "Creating..." : "Create Application"}
          </Button>
        </div>
      )}

      {/* Navigation */}
      {step < 5 && (
        <div style={{ display: "flex", justifyContent: "space-between", marginTop: "2rem" }}>
          <Button
            kind="secondary"
            renderIcon={ArrowLeft}
            onClick={step === 0 ? onCancel : () => setStep(step - 1)}
          >
            {step === 0 ? "Cancel" : "Back"}
          </Button>
          <Button renderIcon={ArrowRight} onClick={() => setStep(step + 1)} disabled={!canNext()}>
            Next
          </Button>
        </div>
      )}
    </div>
  );
}
