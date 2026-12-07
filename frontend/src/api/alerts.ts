import apiClient from "./client";
import type { Alert } from "../types";

export interface AlertFilters {
  status?: string;
  severity?: string;
  application_id?: string;
}

export const alertsApi = {
  list: (filters: AlertFilters = {}) =>
    apiClient.get<Alert[]>("/alerts", { params: filters }).then((r) => r.data),

  acknowledge: (alertId: string, userId: string) =>
    apiClient
      .post<Alert>(`/alerts/${alertId}/acknowledge`, { user_id: userId })
      .then((r) => r.data),

  resolve: (alertId: string) =>
    apiClient.post<Alert>(`/alerts/${alertId}/resolve`).then((r) => r.data),

  checkRpo: () => apiClient.post<Alert[]>("/alerts/check-rpo").then((r) => r.data),
};
