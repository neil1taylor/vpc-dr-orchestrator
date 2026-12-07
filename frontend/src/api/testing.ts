import apiClient from "./client";
import type { DRTest, TestSchedule, DrillResult } from "../types";

export const testingApi = {
  listTests: (applicationId?: string) =>
    apiClient
      .get<DRTest[]>("/tests", { params: applicationId ? { application_id: applicationId } : {} })
      .then((r) => r.data),

  runSandboxTest: (applicationId: string) =>
    apiClient.post<DRTest>("/tests/sandbox", { application_id: applicationId }).then((r) => r.data),

  getTest: (testId: string) => apiClient.get<DRTest>(`/tests/${testId}`).then((r) => r.data),

  listSchedules: () => apiClient.get<TestSchedule[]>("/tests/schedules").then((r) => r.data),

  createSchedule: (data: { application_id: string; frequency: string }) =>
    apiClient.post<TestSchedule>("/tests/schedules", data).then((r) => r.data),

  updateSchedule: (scheduleId: string, data: { frequency?: string; enabled?: boolean }) =>
    apiClient.patch<TestSchedule>(`/tests/schedules/${scheduleId}`, data).then((r) => r.data),

  deleteSchedule: (scheduleId: string) =>
    apiClient.delete(`/tests/schedules/${scheduleId}`).then((r) => r.data),

  startDrill: (applicationId: string) =>
    apiClient
      .post<DrillResult>("/tests/drills", { application_id: applicationId })
      .then((r) => r.data),

  getDrillStatus: (drillId: string) =>
    apiClient.get<DrillResult>(`/tests/drills/${drillId}`).then((r) => r.data),

  confirmDrillStep: (drillId: string, step: string) =>
    apiClient.post<DrillResult>(`/tests/drills/${drillId}/confirm`, { step }).then((r) => r.data),

  cancelDrill: (drillId: string) =>
    apiClient.post<DrillResult>(`/tests/drills/${drillId}/cancel`).then((r) => r.data),
};
