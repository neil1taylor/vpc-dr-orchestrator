import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { runbooksApi } from "../api/runbooks";
import type { RunbookCreate, RunbookUpdate } from "../types";

export function useRunbooks(applicationId?: string) {
  return useQuery({
    queryKey: ["runbooks", applicationId],
    queryFn: () => runbooksApi.list(applicationId),
  });
}

export function useRunbook(runbookId: string) {
  return useQuery({
    queryKey: ["runbooks", "detail", runbookId],
    queryFn: () => runbooksApi.get(runbookId),
    enabled: !!runbookId,
  });
}

export function useCreateRunbook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: RunbookCreate) => runbooksApi.create(data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["runbooks"] }),
  });
}

export function useUpdateRunbook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ runbookId, data }: { runbookId: string; data: RunbookUpdate }) =>
      runbooksApi.update(runbookId, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["runbooks"] }),
  });
}

export function useDeleteRunbook() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (runbookId: string) => runbooksApi.delete(runbookId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["runbooks"] }),
  });
}

export function useRunbookSteps() {
  return useQuery({
    queryKey: ["runbook-steps"],
    queryFn: () => runbooksApi.listSteps(),
  });
}
