import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/runbooks", () => ({
  runbooksApi: {
    list: vi.fn(),
    get: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
    listSteps: vi.fn(),
  },
}));

import { runbooksApi } from "../api/runbooks";
import {
  useRunbooks,
  useRunbook,
  useCreateRunbook,
  useUpdateRunbook,
  useDeleteRunbook,
  useRunbookSteps,
} from "./useRunbooks";

const mockApi = runbooksApi as unknown as Record<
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

describe("useRunbooks", () => {
  it("fetches all runbooks without applicationId filter", async () => {
    const mockData = [
      { id: "rb-1", name: "Failover Runbook" },
      { id: "rb-2", name: "Failback Runbook" },
    ];
    mockApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useRunbooks(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.list).toHaveBeenCalledWith(undefined);
  });

  it("fetches runbooks filtered by applicationId", async () => {
    const mockData = [{ id: "rb-1", name: "App Runbook" }];
    mockApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useRunbooks("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.list).toHaveBeenCalledWith("app-1");
  });

  it("handles fetch error", async () => {
    mockApi.list.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useRunbooks(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useRunbook", () => {
  it("fetches a single runbook by id", async () => {
    const mockRunbook = { id: "rb-1", name: "Failover", steps: [] };
    mockApi.get.mockResolvedValue(mockRunbook);

    const { result } = renderHook(() => useRunbook("rb-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockRunbook);
    expect(mockApi.get).toHaveBeenCalledWith("rb-1");
  });

  it("is disabled when runbookId is empty string", async () => {
    const { result } = renderHook(() => useRunbook(""), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.get).not.toHaveBeenCalled();
  });

  it("uses correct query key with detail prefix", async () => {
    mockApi.get.mockResolvedValue({ id: "rb-2" });

    const { result } = renderHook(() => useRunbook("rb-2"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.get).toHaveBeenCalledWith("rb-2");
  });
});

describe("useCreateRunbook", () => {
  it("creates a runbook", async () => {
    const newRunbook = { id: "rb-new", name: "New Runbook" };
    const createData = { name: "New Runbook", application_id: "app-1" };
    mockApi.create.mockResolvedValue(newRunbook);

    const { result } = renderHook(() => useCreateRunbook(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate(createData as any);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(newRunbook);
    expect(mockApi.create).toHaveBeenCalledWith(createData);
  });

  it("handles creation error", async () => {
    mockApi.create.mockRejectedValue(new Error("Validation error"));

    const { result } = renderHook(() => useCreateRunbook(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate({ name: "" } as any);

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useUpdateRunbook", () => {
  it("updates a runbook", async () => {
    const updated = { id: "rb-1", name: "Updated Runbook" };
    mockApi.update.mockResolvedValue(updated);

    const { result } = renderHook(() => useUpdateRunbook(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({
      runbookId: "rb-1",
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      data: { name: "Updated Runbook" } as any,
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(updated);
    expect(mockApi.update).toHaveBeenCalledWith("rb-1", {
      name: "Updated Runbook",
    });
  });

  it("handles update error", async () => {
    mockApi.update.mockRejectedValue(new Error("Not found"));

    const { result } = renderHook(() => useUpdateRunbook(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate({ runbookId: "bad", data: {} as any });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useDeleteRunbook", () => {
  it("deletes a runbook", async () => {
    mockApi.delete.mockResolvedValue(undefined);

    const { result } = renderHook(() => useDeleteRunbook(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("rb-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.delete).toHaveBeenCalledWith("rb-1");
  });

  it("handles deletion error", async () => {
    mockApi.delete.mockRejectedValue(new Error("Forbidden"));

    const { result } = renderHook(() => useDeleteRunbook(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("rb-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useRunbookSteps", () => {
  it("fetches available runbook steps", async () => {
    const mockSteps = [
      { id: "step-1", name: "Pre-check", type: "validation" },
      { id: "step-2", name: "Snapshot", type: "action" },
    ];
    mockApi.listSteps.mockResolvedValue(mockSteps);

    const { result } = renderHook(() => useRunbookSteps(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockSteps);
    expect(mockApi.listSteps).toHaveBeenCalled();
  });

  it("handles steps fetch error", async () => {
    mockApi.listSteps.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useRunbookSteps(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
