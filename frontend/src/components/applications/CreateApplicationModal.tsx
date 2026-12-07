import { useState } from "react";
import {
  ComposedModal,
  ModalHeader,
  ModalBody,
  ModalFooter,
  TextInput,
  TextArea,
  Select,
  SelectItem,
  InlineNotification,
} from "@carbon/react";
import { TierSelector } from "./TierSelector";
import { useCreateApplication } from "../../hooks/useApplications";
import { useAccounts, useRegions } from "../../hooks/useSettings";
import type { DRTier } from "../../types";

interface CreateApplicationModalProps {
  open: boolean;
  onClose: () => void;
}

export function CreateApplicationModal({ open, onClose }: CreateApplicationModalProps) {
  const { data: accounts } = useAccounts();
  const { data: regions } = useRegions();
  const createMutation = useCreateApplication();

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [tier, setTier] = useState<DRTier>("essential");
  const [accountId, setAccountId] = useState("");
  const [sourceRegion, setSourceRegion] = useState("");
  const [targetRegion, setTargetRegion] = useState("");

  const resetForm = () => {
    setName("");
    setDescription("");
    setTier("essential");
    setAccountId("");
    setSourceRegion("");
    setTargetRegion("");
  };

  const handleSubmit = () => {
    createMutation.mutate(
      {
        name,
        description,
        tier,
        source_region: sourceRegion,
        target_region: targetRegion,
        account_id: accountId,
      },
      {
        onSuccess: () => {
          resetForm();
          onClose();
        },
      },
    );
  };

  const isValid = name && accountId && sourceRegion && targetRegion;

  return (
    <ComposedModal open={open} onClose={onClose}>
      <ModalHeader title="Create Application" />
      <ModalBody>
        {createMutation.isError && (
          <InlineNotification
            kind="error"
            title="Error"
            subtitle="Failed to create application"
            lowContrast
            style={{ marginBottom: "1rem" }}
          />
        )}

        <Select
          id="account-select"
          labelText="Account"
          value={accountId}
          onChange={(e) => setAccountId(e.target.value)}
        >
          <SelectItem value="" text="Select an account" />
          {accounts?.map((acct) => (
            <SelectItem key={acct.id} value={acct.id} text={acct.name} />
          ))}
        </Select>

        <TextInput
          id="app-name"
          labelText="Application name"
          placeholder="e.g. E-Commerce Platform"
          value={name}
          onChange={(e) => setName(e.target.value)}
          style={{ marginTop: "1rem" }}
        />

        <TextArea
          id="app-description"
          labelText="Description"
          placeholder="Describe this application group"
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          style={{ marginTop: "1rem" }}
        />

        <div style={{ marginTop: "1rem" }}>
          <TierSelector value={tier} onChange={setTier} />
        </div>

        <Select
          id="source-region"
          labelText="Source region"
          value={sourceRegion}
          onChange={(e) => setSourceRegion(e.target.value)}
          style={{ marginTop: "1rem" }}
        >
          <SelectItem value="" text="Select source region" />
          {regions?.map((r) => (
            <SelectItem key={r.name} value={r.name} text={r.display_name} />
          ))}
        </Select>

        <Select
          id="target-region"
          labelText="Target region"
          value={targetRegion}
          onChange={(e) => setTargetRegion(e.target.value)}
          style={{ marginTop: "1rem" }}
        >
          <SelectItem value="" text="Select target region" />
          {regions
            ?.filter((r) => r.name !== sourceRegion)
            .map((r) => (
              <SelectItem key={r.name} value={r.name} text={r.display_name} />
            ))}
        </Select>
      </ModalBody>
      <ModalFooter
        primaryButtonText={createMutation.isPending ? "Creating..." : "Create"}
        secondaryButtonText="Cancel"
        onRequestSubmit={handleSubmit}
        onRequestClose={onClose}
        primaryButtonDisabled={!isValid || createMutation.isPending}
      >
        {null}
      </ModalFooter>
    </ComposedModal>
  );
}
