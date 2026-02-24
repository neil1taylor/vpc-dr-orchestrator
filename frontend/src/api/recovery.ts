import apiClient from "./client";
import type { RecoveryEvent, RecoveryListResponse, RecoveryRequest } from "../types";

export const recoveryApi = {
  initiate: (data: RecoveryRequest) =>
    apiClient.post<RecoveryEvent>("/recovery", data).then((r) => r.data),

  list: (applicationId?: string) =>
    apiClient
      .get<RecoveryListResponse>("/recovery", {
        params: applicationId ? { application_id: applicationId } : {},
      })
      .then((r) => r.data),

  getStatus: (eventId: string) =>
    apiClient.get<RecoveryEvent>(`/recovery/${eventId}`).then((r) => r.data),

  confirmStep: (eventId: string) =>
    apiClient.post(`/recovery/${eventId}/confirm`).then((r) => r.data),

  cancel: (eventId: string) => apiClient.post(`/recovery/${eventId}/cancel`).then((r) => r.data),
};
