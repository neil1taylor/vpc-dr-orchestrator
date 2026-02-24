import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/discovery", () => ({
  discoveryApi: {
    startScan: vi.fn(),
    getScanStatus: vi.fn(),
  },
}));

import { discoveryApi } from "../api/discovery";
import { useStartScan, useScanStatus } from "./useDiscovery";

const mockApi = discoveryApi as unknown as Record<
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

describe("useStartScan", () => {
  it("starts a discovery scan with required params", async () => {
    const mockResult = { id: "scan-1", status: "running" };
    mockApi.startScan.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useStartScan(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ accountId: "acct-1", region: "us-south" });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApi.startScan).toHaveBeenCalledWith(
      "acct-1",
      "us-south",
      undefined
    );
  });

  it("starts a discovery scan with optional vpcId", async () => {
    const mockResult = { id: "scan-2", status: "running" };
    mockApi.startScan.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useStartScan(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({
      accountId: "acct-1",
      region: "us-south",
      vpcId: "vpc-123",
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.startScan).toHaveBeenCalledWith(
      "acct-1",
      "us-south",
      "vpc-123"
    );
  });

  it("handles scan start error", async () => {
    mockApi.startScan.mockRejectedValue(new Error("Invalid account"));

    const { result } = renderHook(() => useStartScan(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ accountId: "bad", region: "us-south" });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(Error);
  });
});

describe("useScanStatus", () => {
  it("fetches scan status when scanId is provided", async () => {
    const mockStatus = {
      id: "scan-1",
      status: "completed",
      resources_found: 42,
    };
    mockApi.getScanStatus.mockResolvedValue(mockStatus);

    const { result } = renderHook(() => useScanStatus("scan-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockStatus);
    expect(mockApi.getScanStatus).toHaveBeenCalledWith("scan-1");
  });

  it("is disabled when scanId is null", async () => {
    const { result } = renderHook(() => useScanStatus(null), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.getScanStatus).not.toHaveBeenCalled();
  });

  it("uses correct query key including scanId", async () => {
    mockApi.getScanStatus.mockResolvedValue({ id: "scan-2", status: "running" });

    const { result } = renderHook(() => useScanStatus("scan-2"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.getScanStatus).toHaveBeenCalledWith("scan-2");
  });

  it("handles scan status error", async () => {
    mockApi.getScanStatus.mockRejectedValue(new Error("Scan not found"));

    const { result } = renderHook(() => useScanStatus("bad-scan"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
