import { Modal } from "@carbon/react";

interface RecoveryConfirmProps {
  open: boolean;
  applicationName: string;
  eventType: string;
  onConfirm: () => void;
  onCancel: () => void;
}

export function RecoveryConfirm({
  open,
  applicationName,
  eventType,
  onConfirm,
  onCancel,
}: RecoveryConfirmProps) {
  return (
    <Modal
      open={open}
      danger={eventType === "failover"}
      modalHeading={`Confirm ${eventType}`}
      primaryButtonText="Confirm"
      secondaryButtonText="Cancel"
      onRequestSubmit={onConfirm}
      onRequestClose={onCancel}
    >
      <p>
        You are about to initiate a <strong>{eventType}</strong> for{" "}
        <strong>{applicationName}</strong>. This action will begin the recovery workflow.
      </p>
    </Modal>
  );
}
