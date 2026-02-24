import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/replication", () => ({
  replicationApi: {
    listStatus: vi.fn(),
    getStatus: vi.fn(),
    createSchedule: vi.fn(),
    takeSnapshot: vi.fn(),
  },
}));

import { replicationApi } from "../api/replication";
import {
  useReplicationStatus,
  useAppReplicationStatus,
  useCreateSchedule,
  useTakeSnapshot,
} from "./useReplication";

const mockApi = replicationApi as unknown as Record<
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

describe("useReplicationStatus", () => {
  it("fetches replication status list", async () => {
    const mockData = [
      { application_id: "app-1", status: "active", last_snapshot: "2025-01-01" },
    ];
    mockApi.listStatus.mockResolvedValue(mockData);

    const { result } = renderHook(() => useReplicationStatus(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.listStatus).toHaveBeenCalled();
  });

  it("handles error gracefully", async () => {
    mockApi.listStatus.mockRejectedValue(new Error("API error"));

    const { result } = renderHook(() => useReplicationStatus(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useAppReplicationStatus", () => {
  it("fetches replication status for a specific app", async () => {
    const mockStatus = {
      application_id: "app-1",
      status: "active",
      schedule: "hourly",
    };
    mockApi.getStatus.mockResolvedValue(mockStatus);

    const { result } = renderHook(() => useAppReplicationStatus("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockStatus);
    expect(mockApi.getStatus).toHaveBeenCalledWith("app-1");
  });

  it("is disabled when appId is null", async () => {
    const { result } = renderHook(() => useAppReplicationStatus(null), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.getStatus).not.toHaveBeenCalled();
  });

  it("uses correct query key with appId", async () => {
    mockApi.getStatus.mockResolvedValue({ application_id: "app-2" });

    const { result } = renderHook(() => useAppReplicationStatus("app-2"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.getStatus).toHaveBeenCalledWith("app-2");
  });
});

describe("useCreateSchedule", () => {
  it("creates a replication schedule", async () => {
    const mockResult = { id: "sched-1", application_id: "app-1" };
    mockApi.createSchedule.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useCreateSchedule(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.createSchedule).toHaveBeenCalledWith("app-1");
  });

  it("handles schedule creation error", async () => {
    mockApi.createSchedule.mockRejectedValue(new Error("Already exists"));

    const { result } = renderHook(() => useCreateSchedule(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useTakeSnapshot", () => {
  it("triggers an on-demand snapshot", async () => {
    const mockResult = { snapshot_id: "snap-1", status: "creating" };
    mockApi.takeSnapshot.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useTakeSnapshot(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.takeSnapshot).toHaveBeenCalledWith("app-1");
  });

  it("handles snapshot error", async () => {
    mockApi.takeSnapshot.mockRejectedValue(new Error("No resources"));

    const { result } = renderHook(() => useTakeSnapshot(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
