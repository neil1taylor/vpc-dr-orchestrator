import apiClient from "./client";
import type { Runbook, RunbookCreate, RunbookUpdate, RunbookStep } from "../types";

export const runbooksApi = {
  list: (applicationId?: string) =>
    apiClient
      .get<Runbook[]>("/runbooks", { params: applicationId ? { application_id: applicationId } : {} })
      .then((r) => r.data),

  get: (runbookId: string) =>
    apiClient.get<Runbook>(`/runbooks/${runbookId}`).then((r) => r.data),

  create: (data: RunbookCreate) =>
    apiClient.post<Runbook>("/runbooks", data).then((r) => r.data),

  update: (runbookId: string, data: RunbookUpdate) =>
    apiClient.patch<Runbook>(`/runbooks/${runbookId}`, data).then((r) => r.data),

  delete: (runbookId: string) =>
    apiClient.delete(`/runbooks/${runbookId}`).then((r) => r.data),

  listSteps: () =>
    apiClient.get<RunbookStep[]>("/runbook-steps").then((r) => r.data),
};
