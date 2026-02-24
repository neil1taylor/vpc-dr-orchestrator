import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { k8sApi } from "../api/k8s";

export function useK8sClusters(applicationId: string) {
  return useQuery({
    queryKey: ["k8s-clusters", applicationId],
    queryFn: () => k8sApi.listClusters(applicationId),
    enabled: !!applicationId,
  });
}

export function useDiscoverK8sClusters() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (applicationId: string) => k8sApi.discoverClusters(applicationId),
    onSuccess: (_data, applicationId) => {
      queryClient.invalidateQueries({ queryKey: ["k8s-clusters", applicationId] });
    },
  });
}

export function useBackupK8sCluster() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ applicationId, clusterId }: { applicationId: string; clusterId: string }) =>
      k8sApi.backupCluster(applicationId, clusterId),
    onSuccess: (_data, { applicationId }) => {
      queryClient.invalidateQueries({ queryKey: ["k8s-clusters", applicationId] });
      queryClient.invalidateQueries({ queryKey: ["k8s-backups", applicationId] });
    },
  });
}

export function useK8sBackups(applicationId: string) {
  return useQuery({
    queryKey: ["k8s-backups", applicationId],
    queryFn: () => k8sApi.listBackups(applicationId),
    enabled: !!applicationId,
  });
}
