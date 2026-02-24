import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { recoveryApi } from "../api/recovery";
import type { RecoveryRequest } from "../types";

export function useInitiateRecovery() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: RecoveryRequest) => recoveryApi.initiate(data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["recovery-events"] }),
  });
}

export function useRecoveryEvents(applicationId?: string) {
  return useQuery({
    queryKey: ["recovery-events", applicationId],
    queryFn: () => recoveryApi.list(applicationId),
  });
}

export function useRecoveryStatus(eventId: string | null) {
  return useQuery({
    queryKey: ["recovery", eventId],
    queryFn: () => recoveryApi.getStatus(eventId!),
    enabled: !!eventId,
    refetchInterval: (query) => (query.state.data?.status === "running" ? 2000 : false),
  });
}

export function useConfirmStep() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (eventId: string) => recoveryApi.confirmStep(eventId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["recovery"] }),
  });
}

export function useCancelRecovery() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (eventId: string) => recoveryApi.cancel(eventId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recovery"] });
      queryClient.invalidateQueries({ queryKey: ["recovery-events"] });
    },
  });
}
