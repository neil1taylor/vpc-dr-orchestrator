import apiClient from "./client";
import type {
  Application,
  ApplicationCreate,
  ApplicationUpdate,
  PaginatedResponse,
  Resource,
  ResourceAssignRequest,
} from "../types";

export const applicationsApi = {
  list: (page = 1, pageSize = 20) =>
    apiClient
      .get<PaginatedResponse<Application>>("/applications", {
        params: { page, page_size: pageSize },
      })
      .then((r) => r.data),

  get: (id: string) => apiClient.get<Application>(`/applications/${id}`).then((r) => r.data),

  create: (data: ApplicationCreate) =>
    apiClient.post<Application>("/applications", data).then((r) => r.data),

  update: (id: string, data: ApplicationUpdate) =>
    apiClient.patch<Application>(`/applications/${id}`, data).then((r) => r.data),

  delete: (id: string) => apiClient.delete(`/applications/${id}`).then((r) => r.data),

  assignResources: (appId: string, resourceIds: string[]) =>
    apiClient
      .post<Resource[]>(`/applications/${appId}/resources`, {
        resource_ids: resourceIds,
      } satisfies ResourceAssignRequest)
      .then((r) => r.data),

  unassignResource: (appId: string, resourceId: string) =>
    apiClient.delete(`/applications/${appId}/resources/${resourceId}`).then((r) => r.data),
};
