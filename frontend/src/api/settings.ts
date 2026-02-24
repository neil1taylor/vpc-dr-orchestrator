import apiClient from "./client";
import type { AccountConnection, Region } from "../types";

export const settingsApi = {
  listAccounts: () =>
    apiClient.get<AccountConnection[]>("/settings/accounts").then((r) => r.data),

  connectAccount: (data: { name: string; ibm_cloud_account_id: string; api_key: string }) =>
    apiClient.post<AccountConnection>("/settings/accounts", data).then((r) => r.data),

  listRegions: () => apiClient.get<Region[]>("/settings/regions").then((r) => r.data),
};
