import { Tag } from "@carbon/react";

const statusColors: Record<string, "green" | "red" | "blue" | "gray"> = {
  active: "green",
  protected: "green",
  running: "blue",
  pending: "gray",
  failed: "red",
  completed: "green",
};

interface StatusIndicatorProps {
  status: string;
}

export function StatusIndicator({ status }: StatusIndicatorProps) {
  return (
    <Tag type={statusColors[status] ?? "gray"} size="sm">
      {status}
    </Tag>
  );
}
