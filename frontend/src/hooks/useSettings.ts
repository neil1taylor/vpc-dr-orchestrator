import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { settingsApi } from "../api/settings";

export function useAccounts() {
  return useQuery({
    queryKey: ["accounts"],
    queryFn: settingsApi.listAccounts,
  });
}

export function useConnectAccount() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: settingsApi.connectAccount,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["accounts"] }),
  });
}

export function useRegions() {
  return useQuery({
    queryKey: ["regions"],
    queryFn: settingsApi.listRegions,
    staleTime: Infinity,
  });
}
