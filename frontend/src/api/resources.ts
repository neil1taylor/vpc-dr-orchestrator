import apiClient from "./client";
import type { Resource, PaginatedResponse } from "../types";

export interface ResourceFilters {
  page?: number;
  page_size?: number;
  region?: string;
  resource_type?: string;
  vpc_id?: string;
  account_id?: string;
  application_id?: string;
  unassigned?: boolean;
}

export const resourcesApi = {
  list: (params: ResourceFilters = {}) =>
    apiClient
      .get<PaginatedResponse<Resource>>("/resources", { params })
      .then((r) => r.data),

  get: (id: string) =>
    apiClient.get<Resource>(`/resources/${id}`).then((r) => r.data),
};
