import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { resourcesApi, type ResourceFilters } from "../api/resources";
import { applicationsApi } from "../api/applications";

export function useResources(filters: ResourceFilters = {}) {
  return useQuery({
    queryKey: ["resources", filters],
    queryFn: () => resourcesApi.list(filters),
  });
}

export function useResource(id: string) {
  return useQuery({
    queryKey: ["resources", id],
    queryFn: () => resourcesApi.get(id),
    enabled: !!id,
  });
}

export function useAssignResources() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ appId, resourceIds }: { appId: string; resourceIds: string[] }) =>
      applicationsApi.assignResources(appId, resourceIds),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["resources"] });
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });
}

export function useUnassignResource() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ appId, resourceId }: { appId: string; resourceId: string }) =>
      applicationsApi.unassignResource(appId, resourceId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["resources"] });
      queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });
}
