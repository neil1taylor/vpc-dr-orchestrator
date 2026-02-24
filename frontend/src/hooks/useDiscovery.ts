import { useMutation, useQuery } from "@tanstack/react-query";
import { discoveryApi } from "../api/discovery";

export function useStartScan() {
  return useMutation({
    mutationFn: ({
      accountId,
      region,
      vpcId,
    }: {
      accountId: string;
      region: string;
      vpcId?: string;
    }) => discoveryApi.startScan(accountId, region, vpcId),
  });
}

export function useScanStatus(scanId: string | null) {
  return useQuery({
    queryKey: ["discovery", "scan", scanId],
    queryFn: () => discoveryApi.getScanStatus(scanId!),
    enabled: !!scanId,
    refetchInterval: (query) => (query.state.data?.status === "running" ? 3000 : false),
  });
}
