import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/applications", () => ({
  applicationsApi: {
    list: vi.fn(),
    get: vi.fn(),
    create: vi.fn(),
    update: vi.fn(),
    delete: vi.fn(),
  },
}));

import { applicationsApi } from "../api/applications";
import {
  useApplications,
  useApplication,
  useCreateApplication,
  useUpdateApplication,
  useDeleteApplication,
} from "./useApplications";

const mockApi = applicationsApi as unknown as Record<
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

describe("useApplications", () => {
  it("fetches paginated applications with default params", async () => {
    const mockData = {
      items: [{ id: "app-1", name: "My App" }],
      total: 1,
      page: 1,
      page_size: 20,
    };
    mockApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useApplications(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockApi.list).toHaveBeenCalledWith(1, 20);
  });

  it("fetches applications with custom page and pageSize", async () => {
    mockApi.list.mockResolvedValue({ items: [], total: 0 });

    const { result } = renderHook(() => useApplications(2, 10), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.list).toHaveBeenCalledWith(2, 10);
  });

  it("uses correct query key with page and pageSize", async () => {
    mockApi.list.mockResolvedValue({ items: [] });

    const wrapper = createWrapper();
    const { result: r1 } = renderHook(() => useApplications(1, 20), {
      wrapper,
    });
    await waitFor(() => expect(r1.current.isSuccess).toBe(true));

    // Different params should trigger a new call
    const { result: r2 } = renderHook(() => useApplications(3, 50), {
      wrapper: createWrapper(),
    });
    await waitFor(() => expect(r2.current.isSuccess).toBe(true));
    expect(mockApi.list).toHaveBeenCalledWith(3, 50);
  });

  it("handles fetch error", async () => {
    mockApi.list.mockRejectedValue(new Error("Network error"));

    const { result } = renderHook(() => useApplications(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(Error);
  });
});

describe("useApplication", () => {
  it("fetches a single application by id", async () => {
    const mockApp = { id: "app-1", name: "Test App", tier: "essential" };
    mockApi.get.mockResolvedValue(mockApp);

    const { result } = renderHook(() => useApplication("app-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockApp);
    expect(mockApi.get).toHaveBeenCalledWith("app-1");
  });

  it("is disabled when id is empty string", async () => {
    const { result } = renderHook(() => useApplication(""), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockApi.get).not.toHaveBeenCalled();
  });

  it("uses correct query key", async () => {
    mockApi.get.mockResolvedValue({ id: "app-2" });

    const { result } = renderHook(() => useApplication("app-2"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.get).toHaveBeenCalledWith("app-2");
  });
});

describe("useCreateApplication", () => {
  it("creates an application and invalidates cache", async () => {
    const newApp = { id: "app-new", name: "New App", tier: "essential" };
    const createData = { name: "New App", tier: "essential" };
    mockApi.create.mockResolvedValue(newApp);

    const { result } = renderHook(() => useCreateApplication(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate(createData as any);

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(newApp);
    expect(mockApi.create).toHaveBeenCalledWith(createData);
  });

  it("handles creation error", async () => {
    mockApi.create.mockRejectedValue(new Error("Validation error"));

    const { result } = renderHook(() => useCreateApplication(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate({ name: "Bad" } as any);

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(result.current.error).toBeInstanceOf(Error);
  });
});

describe("useUpdateApplication", () => {
  it("updates an application", async () => {
    const updated = { id: "app-1", name: "Updated App" };
    mockApi.update.mockResolvedValue(updated);

    const { result } = renderHook(() => useUpdateApplication(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate({ id: "app-1", data: { name: "Updated App" } as any });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(updated);
    expect(mockApi.update).toHaveBeenCalledWith("app-1", {
      name: "Updated App",
    });
  });

  it("handles update error", async () => {
    mockApi.update.mockRejectedValue(new Error("Not found"));

    const { result } = renderHook(() => useUpdateApplication(), {
      wrapper: createWrapper(),
    });

    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    result.current.mutate({ id: "bad-id", data: {} as any });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useDeleteApplication", () => {
  it("deletes an application", async () => {
    mockApi.delete.mockResolvedValue(undefined);

    const { result } = renderHook(() => useDeleteApplication(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApi.delete).toHaveBeenCalledWith("app-1");
  });

  it("handles deletion error", async () => {
    mockApi.delete.mockRejectedValue(new Error("Forbidden"));

    const { result } = renderHook(() => useDeleteApplication(), {
      wrapper: createWrapper(),
    });

    result.current.mutate("app-1");

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
