import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/settings", () => ({
  settingsApi: {
    listAccounts: vi.fn(),
    connectAccount: vi.fn(),
    listRegions: vi.fn(),
  },
}));

import { settingsApi } from "../api/settings";
import { useAccounts, useConnectAccount, useRegions } from "./useSettings";

const mockApi = settingsApi as unknown as Record<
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

describe("useAccounts", () => {
  it("fetches list of connected accounts", async () => {
    const mockData = [
      { id: "acct-1", name: "Production Account", status: "connected" },
      { id: "acct-2", name: "Staging Account", status: "connected" },
    ];
    mockApi.listAccounts.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAccounts(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.listAccounts).toHaveBeenCalled();
  });

  it("handles empty accounts list", async () => {
    mockApi.listAccounts.mockResolvedValue([]);

    const { result } = renderHook(() => useAccounts(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual([]);
  });

  it("handles fetch error", async () => {
    mockApi.listAccounts.mockRejectedValue(new Error("Unauthorized"));

    const { result } = renderHook(() => useAccounts(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useConnectAccount", () => {
  it("connects a new account", async () => {
    const mockResult = { id: "acct-new", name: "New Account", status: "connected" };
    const connectData = { name: "New Account", api_key: "key-123" };
    mockApi.connectAccount.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useConnectAccount(), {
      wrapper: createWrapper(),
    });

    result.current.mutate(connectData);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    // connectAccount is passed directly as mutationFn, so TanStack Query
    // passes additional internal context as a second argument
    expect(mockApi.connectAccount).toHaveBeenCalled();
    expect(mockApi.connectAccount.mock.calls[0][0]).toEqual(connectData);
  });

  it("handles connection error", async () => {
    mockApi.connectAccount.mockRejectedValue(new Error("Invalid API key"));

    const { result } = renderHook(() => useConnectAccount(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ name: "Bad", api_key: "invalid" });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useRegions", () => {
  it("fetches available regions", async () => {
    const mockData = [
      { id: "us-south", name: "Dallas", status: "available" },
      { id: "us-east", name: "Washington DC", status: "available" },
      { id: "eu-gb", name: "London", status: "available" },
    ];
    mockApi.listRegions.mockResolvedValue(mockData);

    const { result } = renderHook(() => useRegions(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.listRegions).toHaveBeenCalled();
  });

  it("handles empty regions list", async () => {
    mockApi.listRegions.mockResolvedValue([]);

    const { result } = renderHook(() => useRegions(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual([]);
  });

  it("handles fetch error", async () => {
    mockApi.listRegions.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useRegions(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
