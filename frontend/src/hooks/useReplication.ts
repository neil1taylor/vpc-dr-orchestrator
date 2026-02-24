import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { replicationApi } from "../api/replication";

export function useReplicationStatus() {
  return useQuery({
    queryKey: ["replication"],
    queryFn: replicationApi.listStatus,
    refetchInterval: 30_000,
  });
}

export function useAppReplicationStatus(appId: string | null) {
  return useQuery({
    queryKey: ["replication", appId],
    queryFn: () => replicationApi.getStatus(appId!),
    enabled: !!appId,
  });
}

export function useCreateSchedule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (applicationId: string) => replicationApi.createSchedule(applicationId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["replication"] });
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });
}

export function useTakeSnapshot() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (applicationId: string) => replicationApi.takeSnapshot(applicationId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["replication"] });
    },
  });
}
