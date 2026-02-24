import { Select, SelectItem } from "@carbon/react";
import { useQuery } from "@tanstack/react-query";
import apiClient from "../../api/client";
import type { Tenant } from "../../types";

interface TenantSelectorProps {
  selectedTenantId: string | null;
  onSelect: (tenantId: string) => void;
}

export function TenantSelector({ selectedTenantId, onSelect }: TenantSelectorProps) {
  const { data: tenants } = useQuery<Tenant[]>({
    queryKey: ["tenants"],
    queryFn: async () => {
      const resp = await apiClient.get("/tenants");
      return resp.data.items ?? resp.data;
    },
  });

  if (!tenants || tenants.length <= 1) return null;

  return (
    <Select
      id="tenant-selector"
      labelText=""
      value={selectedTenantId || ""}
      onChange={(e: React.ChangeEvent<HTMLSelectElement>) => onSelect(e.target.value)}
      size="sm"
      style={{ minWidth: "180px" }}
    >
      {tenants.map((t) => (
        <SelectItem key={t.id} value={t.id} text={t.name} />
      ))}
    </Select>
  );
}
