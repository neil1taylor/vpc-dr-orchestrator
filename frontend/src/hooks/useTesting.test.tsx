import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/testing", () => ({
  testingApi: {
    listTests: vi.fn(),
    runSandboxTest: vi.fn(),
    listSchedules: vi.fn(),
    createSchedule: vi.fn(),
    updateSchedule: vi.fn(),
    deleteSchedule: vi.fn(),
    startDrill: vi.fn(),
    getDrillStatus: vi.fn(),
    confirmDrillStep: vi.fn(),
    cancelDrill: vi.fn(),
  },
}));

import { testingApi } from "../api/testing";
import {
  useTests,
  useRunSandboxTest,
  useTestSchedules,
  useCreateTestSchedule,
  useUpdateTestSchedule,
  useDeleteTestSchedule,
  useStartDrill,
  useDrillStatus,
  useConfirmDrillStep,
  useCancelDrill,
} from "./useTesting";

const mockApi = testingApi as unknown as Record<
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

describe("useTests", () => {
  it("fetches all tests without applicationId", async () => {
    const mockData = [
      { id: "test-1", status: "passed", application_id: "app-1" },
    ];
    mockApi.listTests.mockResolvedValue(mockData);

    const { result } = renderHook(() => useTests(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.listTests).toHaveBeenCalledWith(undefined);
  });

  it("fetches tests filtered by applicationId", async () => {
    mockApi.listTests.mockResolvedValue([]);

    const { result } = renderHook(() => useTests("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.listTests).toHaveBeenCalledWith("app-1");
  });

  it("handles fetch error", async () => {
    mockApi.listTests.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useTests(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useRunSandboxTest", () => {
  it("runs a sandbox test for an application", async () => {
    const mockResult = { id: "test-new", status: "running" };
    mockApi.runSandboxTest.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useRunSandboxTest(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.runSandboxTest).toHaveBeenCalledWith("app-1");
  });

  it("handles sandbox test error", async () => {
    mockApi.runSandboxTest.mockRejectedValue(new Error("No resources"));

    const { result } = renderHook(() => useRunSandboxTest(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useTestSchedules", () => {
  it("fetches test schedules", async () => {
    const mockData = [
      { id: "sched-1", application_id: "app-1", frequency: "weekly" },
    ];
    mockApi.listSchedules.mockResolvedValue(mockData);

    const { result } = renderHook(() => useTestSchedules(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.listSchedules).toHaveBeenCalled();
  });
});

describe("useCreateTestSchedule", () => {
  it("creates a test schedule", async () => {
    const mockResult = { id: "sched-new", application_id: "app-1" };
    const scheduleData = { application_id: "app-1", frequency: "daily" };
    mockApi.createSchedule.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useCreateTestSchedule(), {
      wrapper: createWrapper(),
    });

    result.current.mutate(scheduleData);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.createSchedule).toHaveBeenCalledWith(scheduleData);
  });

  it("handles creation error", async () => {
    mockApi.createSchedule.mockRejectedValue(new Error("Invalid frequency"));

    const { result } = renderHook(() => useCreateTestSchedule(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ application_id: "app-1", frequency: "bad" });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useUpdateTestSchedule", () => {
  it("updates a test schedule frequency", async () => {
    const mockResult = { id: "sched-1", frequency: "monthly" };
    mockApi.updateSchedule.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useUpdateTestSchedule(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({
      id: "sched-1",
      data: { frequency: "monthly" },
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.updateSchedule).toHaveBeenCalledWith("sched-1", {
      frequency: "monthly",
    });
  });

  it("updates a test schedule enabled state", async () => {
    mockApi.updateSchedule.mockResolvedValue({ id: "sched-1", enabled: false });

    const { result } = renderHook(() => useUpdateTestSchedule(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({
      id: "sched-1",
      data: { enabled: false },
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.updateSchedule).toHaveBeenCalledWith("sched-1", {
      enabled: false,
    });
  });
});

describe("useDeleteTestSchedule", () => {
  it("deletes a test schedule", async () => {
    mockApi.deleteSchedule.mockResolvedValue(undefined);

    const { result } = renderHook(() => useDeleteTestSchedule(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("sched-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.deleteSchedule).toHaveBeenCalledWith("sched-1");
  });

  it("handles deletion error", async () => {
    mockApi.deleteSchedule.mockRejectedValue(new Error("Not found"));

    const { result } = renderHook(() => useDeleteTestSchedule(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("bad-id");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useStartDrill", () => {
  it("starts a drill for an application", async () => {
    const mockResult = { id: "drill-1", status: "running" };
    mockApi.startDrill.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useStartDrill(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.startDrill).toHaveBeenCalledWith("app-1");
  });

  it("handles drill start error", async () => {
    mockApi.startDrill.mockRejectedValue(new Error("Application not ready"));

    const { result } = renderHook(() => useStartDrill(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useDrillStatus", () => {
  it("fetches drill status when drillId is provided", async () => {
    const mockStatus = { id: "drill-1", status: "completed", score: 95 };
    mockApi.getDrillStatus.mockResolvedValue(mockStatus);

    const { result } = renderHook(() => useDrillStatus("drill-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockStatus);
    expect(mockApi.getDrillStatus).toHaveBeenCalledWith("drill-1");
  });

  it("is disabled when drillId is null", async () => {
    const { result } = renderHook(() => useDrillStatus(null), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.getDrillStatus).not.toHaveBeenCalled();
  });

  it("handles drill status error", async () => {
    mockApi.getDrillStatus.mockRejectedValue(new Error("Not found"));

    const { result } = renderHook(() => useDrillStatus("bad-id"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useConfirmDrillStep", () => {
  it("confirms a drill step", async () => {
    mockApi.confirmDrillStep.mockResolvedValue({ status: "confirmed" });

    const { result } = renderHook(() => useConfirmDrillStep(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ drillId: "drill-1", step: "pre-check" });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.confirmDrillStep).toHaveBeenCalledWith(
      "drill-1",
      "pre-check"
    );
  });

  it("handles step confirmation error", async () => {
    mockApi.confirmDrillStep.mockRejectedValue(new Error("Invalid step"));

    const { result } = renderHook(() => useConfirmDrillStep(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ drillId: "drill-1", step: "bad-step" });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useCancelDrill", () => {
  it("cancels a running drill", async () => {
    mockApi.cancelDrill.mockResolvedValue({ id: "drill-1", status: "cancelled" });

    const { result } = renderHook(() => useCancelDrill(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("drill-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.cancelDrill).toHaveBeenCalledWith("drill-1");
  });

  it("handles cancel error", async () => {
    mockApi.cancelDrill.mockRejectedValue(new Error("Already completed"));

    const { result } = renderHook(() => useCancelDrill(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("drill-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
