import apiClient from "./client";
import type { K8sCluster, K8sBackupRecord } from "../types";

export const k8sApi = {
  listClusters: (applicationId: string) =>
    apiClient
      .get<K8sCluster[]>(`/applications/${applicationId}/k8s/clusters`)
      .then((r) => r.data),

  discoverClusters: (applicationId: string) =>
    apiClient
      .post<K8sCluster[]>(`/applications/${applicationId}/k8s/discover`)
      .then((r) => r.data),

  backupCluster: (applicationId: string, clusterId: string) =>
    apiClient
      .post<K8sBackupRecord>(`/applications/${applicationId}/k8s/clusters/${clusterId}/backup`)
      .then((r) => r.data),

  listBackups: (applicationId: string) =>
    apiClient
      .get<K8sBackupRecord[]>(`/applications/${applicationId}/k8s/backups`)
      .then((r) => r.data),
};
