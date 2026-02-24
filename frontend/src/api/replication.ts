import apiClient from "./client";
import type { ReplicationSchedule, ReplicationStatus, SnapshotRecord } from "../types";

export const replicationApi = {
  listStatus: () =>
    apiClient.get<ReplicationStatus[]>("/replication").then((r) => r.data),

  getStatus: (appId: string) =>
    apiClient.get<ReplicationStatus>(`/replication/${appId}`).then((r) => r.data),

  createSchedule: (applicationId: string) =>
    apiClient
      .post<ReplicationSchedule>("/replication/schedules", { application_id: applicationId })
      .then((r) => r.data),

  takeSnapshot: (applicationId: string) =>
    apiClient
      .post<SnapshotRecord[]>("/replication/snapshots", { application_id: applicationId })
      .then((r) => r.data),

  copyCrossRegion: (appId: string) =>
    apiClient
      .post<SnapshotRecord[]>(`/replication/${appId}/copy-cross-region`)
      .then((r) => r.data),
};
