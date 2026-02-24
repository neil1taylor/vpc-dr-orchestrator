import apiClient from "./client";
import type { DiscoveryScan, GroupingSuggestionsResponse } from "../types";

export const discoveryApi = {
  startScan: (accountId: string, region: string, vpcId?: string) =>
    apiClient
      .post<DiscoveryScan>("/discovery/scan", {
        account_id: accountId,
        region,
        vpc_id: vpcId,
      })
      .then((r) => r.data),

  getScanStatus: (scanId: string) =>
    apiClient.get<DiscoveryScan>(`/discovery/scan/${scanId}`).then((r) => r.data),

  suggestGroupings: (accountId?: string, region?: string) =>
    apiClient
      .post<GroupingSuggestionsResponse>("/discovery/suggest-groupings", null, {
        params: { account_id: accountId, region },
      })
      .then((r) => r.data),
};
