import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/k8s", () => ({
  k8sApi: {
    listClusters: vi.fn(),
    discoverClusters: vi.fn(),
    backupCluster: vi.fn(),
    listBackups: vi.fn(),
  },
}));

import { k8sApi } from "../api/k8s";
import {
  useK8sClusters,
  useDiscoverK8sClusters,
  useBackupK8sCluster,
  useK8sBackups,
} from "./useK8s";

const mockApi = k8sApi as unknown as Record<
  string,
  ReturnType<typeof vi.fn>
>;

function createWrapper() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
    );
  };
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("useK8sClusters", () => {
  it("fetches K8s clusters for an application", async () => {
    const mockData = [
      { id: "cluster-1", name: "prod-cluster", status: "running" },
      { id: "cluster-2", name: "staging-cluster", status: "running" },
    ];
    mockApi.listClusters.mockResolvedValue(mockData);

    const { result } = renderHook(() => useK8sClusters("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.listClusters).toHaveBeenCalledWith("app-1");
  });

  it("is disabled when applicationId is empty string", async () => {
    const { result } = renderHook(() => useK8sClusters(""), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.listClusters).not.toHaveBeenCalled();
  });

  it("handles fetch error", async () => {
    mockApi.listClusters.mockRejectedValue(new Error("Not found"));

    const { result } = renderHook(() => useK8sClusters("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useDiscoverK8sClusters", () => {
  it("discovers K8s clusters for an application", async () => {
    const mockResult = {
      discovered: 3,
      clusters: [{ id: "cluster-new", name: "discovered-cluster" }],
    };
    mockApi.discoverClusters.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useDiscoverK8sClusters(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.discoverClusters).toHaveBeenCalledWith("app-1");
  });

  it("handles discovery error", async () => {
    mockApi.discoverClusters.mockRejectedValue(
      new Error("No K8s access configured")
    );

    const { result } = renderHook(() => useDiscoverK8sClusters(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useBackupK8sCluster", () => {
  it("backs up a K8s cluster", async () => {
    const mockResult = { backup_id: "bk-1", status: "creating" };
    mockApi.backupCluster.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useBackupK8sCluster(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({
      applicationId: "app-1",
      clusterId: "cluster-1",
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.backupCluster).toHaveBeenCalledWith("app-1", "cluster-1");
  });

  it("handles backup error", async () => {
    mockApi.backupCluster.mockRejectedValue(
      new Error("Cluster not reachable")
    );

    const { result } = renderHook(() => useBackupK8sCluster(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({
      applicationId: "app-1",
      clusterId: "cluster-1",
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useK8sBackups", () => {
  it("fetches K8s backups for an application", async () => {
    const mockData = [
      {
        id: "bk-1",
        cluster_id: "cluster-1",
        status: "completed",
        created_at: "2025-01-01T00:00:00Z",
      },
      {
        id: "bk-2",
        cluster_id: "cluster-1",
        status: "completed",
        created_at: "2025-01-02T00:00:00Z",
      },
    ];
    mockApi.listBackups.mockResolvedValue(mockData);

    const { result } = renderHook(() => useK8sBackups("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.listBackups).toHaveBeenCalledWith("app-1");
  });

  it("is disabled when applicationId is empty string", async () => {
    const { result } = renderHook(() => useK8sBackups(""), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.listBackups).not.toHaveBeenCalled();
  });

  it("handles fetch error", async () => {
    mockApi.listBackups.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useK8sBackups("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
