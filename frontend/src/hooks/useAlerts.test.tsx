import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/alerts", () => ({
  alertsApi: {
    list: vi.fn(),
    acknowledge: vi.fn(),
    resolve: vi.fn(),
  },
}));

import { alertsApi } from "../api/alerts";
import { useAlerts, useAcknowledgeAlert, useResolveAlert } from "./useAlerts";

const mockApi = alertsApi as unknown as Record<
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

describe("useAlerts", () => {
  it("fetches alerts with default empty filters", async () => {
    const mockData = [
      { id: "alert-1", severity: "critical", message: "RPO breach" },
      { id: "alert-2", severity: "warning", message: "Agent offline" },
    ];
    mockApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAlerts(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.list).toHaveBeenCalledWith({});
  });

  it("fetches alerts with status filter", async () => {
    const mockData = [{ id: "alert-1", status: "active" }];
    mockApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAlerts({ status: "active" }), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.list).toHaveBeenCalledWith({ status: "active" });
  });

  it("fetches alerts with severity filter", async () => {
    mockApi.list.mockResolvedValue([]);

    const { result } = renderHook(() => useAlerts({ severity: "critical" }), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.list).toHaveBeenCalledWith({ severity: "critical" });
  });

  it("fetches alerts with application_id filter", async () => {
    mockApi.list.mockResolvedValue([]);

    const { result } = renderHook(
      () => useAlerts({ application_id: "app-1" }),
      { wrapper: createWrapper() }
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.list).toHaveBeenCalledWith({ application_id: "app-1" });
  });

  it("fetches alerts with multiple filters", async () => {
    mockApi.list.mockResolvedValue([]);

    const filters = { status: "active", severity: "critical" };
    const { result } = renderHook(() => useAlerts(filters), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.list).toHaveBeenCalledWith(filters);
  });

  it("handles fetch error", async () => {
    mockApi.list.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useAlerts(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useAcknowledgeAlert", () => {
  it("acknowledges an alert with alertId and userId", async () => {
    const mockResult = {
      id: "alert-1",
      status: "acknowledged",
      acknowledged_by: "user-1",
    };
    mockApi.acknowledge.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useAcknowledgeAlert(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ alertId: "alert-1", userId: "user-1" });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.acknowledge).toHaveBeenCalledWith("alert-1", "user-1");
  });

  it("handles acknowledge error", async () => {
    mockApi.acknowledge.mockRejectedValue(new Error("Already acknowledged"));

    const { result } = renderHook(() => useAcknowledgeAlert(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ alertId: "alert-1", userId: "user-1" });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useResolveAlert", () => {
  it("resolves an alert", async () => {
    const mockResult = { id: "alert-1", status: "resolved" };
    mockApi.resolve.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useResolveAlert(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("alert-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.resolve).toHaveBeenCalledWith("alert-1");
  });

  it("handles resolve error", async () => {
    mockApi.resolve.mockRejectedValue(new Error("Alert not found"));

    const { result } = renderHook(() => useResolveAlert(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("bad-id");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
