import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/agents", () => ({
  agentsApi: {
    list: vi.fn(),
    get: vi.fn(),
  },
}));

import { agentsApi } from "../api/agents";
import { useAgents, useAgent } from "./useAgents";

const mockApi = agentsApi as unknown as Record<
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

describe("useAgents", () => {
  it("fetches list of agents", async () => {
    const mockData = [
      {
        id: "agent-1",
        name: "DR Agent US-South",
        status: "online",
        region: "us-south",
      },
      {
        id: "agent-2",
        name: "DR Agent US-East",
        status: "offline",
        region: "us-east",
      },
    ];
    mockApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useAgents(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.list).toHaveBeenCalled();
  });

  it("handles empty agent list", async () => {
    mockApi.list.mockResolvedValue([]);

    const { result } = renderHook(() => useAgents(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual([]);
  });

  it("handles fetch error", async () => {
    mockApi.list.mockRejectedValue(new Error("Network error"));

    const { result } = renderHook(() => useAgents(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(Error);
  });
});

describe("useAgent", () => {
  it("fetches a single agent by id", async () => {
    const mockAgent = {
      id: "agent-1",
      name: "DR Agent US-South",
      status: "online",
      region: "us-south",
      version: "1.2.0",
    };
    mockApi.get.mockResolvedValue(mockAgent);

    const { result } = renderHook(() => useAgent("agent-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockAgent);
    expect(mockApi.get).toHaveBeenCalledWith("agent-1");
  });

  it("is disabled when id is empty string", async () => {
    const { result } = renderHook(() => useAgent(""), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.get).not.toHaveBeenCalled();
  });

  it("handles fetch error for single agent", async () => {
    mockApi.get.mockRejectedValue(new Error("Agent not found"));

    const { result } = renderHook(() => useAgent("bad-id"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
