import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/recovery", () => ({
  recoveryApi: {
    initiate: vi.fn(),
    list: vi.fn(),
    getStatus: vi.fn(),
    confirmStep: vi.fn(),
    cancel: vi.fn(),
  },
}));

import { recoveryApi } from "../api/recovery";
import {
  useInitiateRecovery,
  useRecoveryEvents,
  useRecoveryStatus,
  useConfirmStep,
  useCancelRecovery,
} from "./useRecovery";

const mockApi = recoveryApi as unknown as Record<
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

describe("useInitiateRecovery", () => {
  it("initiates a recovery event", async () => {
    const mockResult = { id: "evt-1", status: "running" };
    const recoveryData = {
      application_id: "app-1",
      type: "failover",
      target_region: "us-east",
    };
    mockApi.initiate.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useInitiateRecovery(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate(recoveryData as any);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.initiate).toHaveBeenCalledWith(recoveryData);
  });

  it("handles initiation error", async () => {
    mockApi.initiate.mockRejectedValue(new Error("Precondition failed"));

    const { result } = renderHook(() => useInitiateRecovery(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate({ application_id: "app-1" } as any);

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useRecoveryEvents", () => {
  it("fetches all recovery events without applicationId", async () => {
    const mockData = [
      { id: "evt-1", application_id: "app-1", status: "completed" },
      { id: "evt-2", application_id: "app-2", status: "running" },
    ];
    mockApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useRecoveryEvents(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.list).toHaveBeenCalledWith(undefined);
  });

  it("fetches recovery events filtered by applicationId", async () => {
    const mockData = [{ id: "evt-1", application_id: "app-1" }];
    mockApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useRecoveryEvents("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.list).toHaveBeenCalledWith("app-1");
  });

  it("handles fetch error", async () => {
    mockApi.list.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useRecoveryEvents(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useRecoveryStatus", () => {
  it("fetches recovery status for an event", async () => {
    const mockStatus = {
      id: "evt-1",
      status: "running",
      progress: 45,
      current_step: "provisioning",
    };
    mockApi.getStatus.mockResolvedValue(mockStatus);

    const { result } = renderHook(() => useRecoveryStatus("evt-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockStatus);
    expect(mockApi.getStatus).toHaveBeenCalledWith("evt-1");
  });

  it("is disabled when eventId is null", async () => {
    const { result } = renderHook(() => useRecoveryStatus(null), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.getStatus).not.toHaveBeenCalled();
  });

  it("handles status fetch error", async () => {
    mockApi.getStatus.mockRejectedValue(new Error("Event not found"));

    const { result } = renderHook(() => useRecoveryStatus("bad-id"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useConfirmStep", () => {
  it("confirms a recovery step", async () => {
    const mockResult = { status: "confirmed", next_step: "dns_update" };
    mockApi.confirmStep.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useConfirmStep(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("evt-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.confirmStep).toHaveBeenCalledWith("evt-1");
  });

  it("handles step confirmation error", async () => {
    mockApi.confirmStep.mockRejectedValue(new Error("No pending step"));

    const { result } = renderHook(() => useConfirmStep(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("evt-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useCancelRecovery", () => {
  it("cancels a running recovery", async () => {
    const mockResult = { id: "evt-1", status: "cancelled" };
    mockApi.cancel.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useCancelRecovery(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("evt-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.cancel).toHaveBeenCalledWith("evt-1");
  });

  it("handles cancel error", async () => {
    mockApi.cancel.mockRejectedValue(new Error("Already completed"));

    const { result } = renderHook(() => useCancelRecovery(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("evt-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
