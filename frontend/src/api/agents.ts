import apiClient from "./client";
import type { DRAgent } from "../types";

export const agentsApi = {
  list: () =>
    apiClient.get<DRAgent[]>("/agents").then((r) => r.data),

  get: (id: string) =>
    apiClient.get<DRAgent>(`/agents/${id}`).then((r) => r.data),
};
