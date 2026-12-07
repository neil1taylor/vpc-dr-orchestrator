import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { testingApi } from "../api/testing";

export function useTests(applicationId?: string) {
  return useQuery({
    queryKey: ["tests", applicationId],
    queryFn: () => testingApi.listTests(applicationId),
  });
}

export function useRunSandboxTest() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (applicationId: string) => testingApi.runSandboxTest(applicationId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tests"] });
    },
  });
}

export function useTestSchedules() {
  return useQuery({
    queryKey: ["test-schedules"],
    queryFn: testingApi.listSchedules,
  });
}

export function useCreateTestSchedule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: { application_id: string; frequency: string }) =>
      testingApi.createSchedule(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["test-schedules"] });
    },
  });
}

export function useUpdateTestSchedule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }: { id: string; data: { frequency?: string; enabled?: boolean } }) =>
      testingApi.updateSchedule(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["test-schedules"] });
    },
  });
}

export function useDeleteTestSchedule() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => testingApi.deleteSchedule(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["test-schedules"] });
    },
  });
}

export function useStartDrill() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (applicationId: string) => testingApi.startDrill(applicationId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tests"] });
    },
  });
}

export function useDrillStatus(drillId: string | null) {
  return useQuery({
    queryKey: ["drill", drillId],
    queryFn: () => testingApi.getDrillStatus(drillId!),
    enabled: !!drillId,
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "running" || status === "verifying" || status === "cutting_back"
        ? 2000
        : false;
    },
  });
}

export function useConfirmDrillStep() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ drillId, step }: { drillId: string; step: string }) =>
      testingApi.confirmDrillStep(drillId, step),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["drill"] });
    },
  });
}

export function useCancelDrill() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (drillId: string) => testingApi.cancelDrill(drillId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["drill"] });
      queryClient.invalidateQueries({ queryKey: ["tests"] });
    },
  });
}
