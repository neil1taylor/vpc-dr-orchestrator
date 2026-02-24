import { Button } from "@carbon/react";

interface EmptyStateProps {
  title: string;
  description: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function EmptyState({ title, description, actionLabel, onAction }: EmptyStateProps) {
  return (
    <div style={{ textAlign: "center", padding: "4rem 2rem" }}>
      <h3>{title}</h3>
      <p style={{ color: "var(--cds-text-secondary)", margin: "1rem 0" }}>{description}</p>
      {actionLabel && onAction && (
        <Button kind="primary" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </div>
  );
}
