import { describe, it, expect, vi, beforeEach } from "vitest";
import { renderHook, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";

vi.mock("../api/resources", () => ({
  resourcesApi: {
    list: vi.fn(),
    get: vi.fn(),
  },
}));

vi.mock("../api/applications", () => ({
  applicationsApi: {
    assignResources: vi.fn(),
    unassignResource: vi.fn(),
  },
}));

import { resourcesApi } from "../api/resources";
import { applicationsApi } from "../api/applications";
import {
  useResources,
  useResource,
  useAssignResources,
  useUnassignResource,
} from "./useResources";

const mockResourcesApi = resourcesApi as unknown as Record<
  string,
  ReturnType<typeof vi.fn>
>;
const mockApplicationsApi = applicationsApi as unknown as Record<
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

describe("useResources", () => {
  it("fetches resources with default empty filters", async () => {
    const mockData = {
      items: [
        { id: "res-1", name: "web-server-1", type: "vsi" },
        { id: "res-2", name: "db-server-1", type: "vsi" },
      ],
      total: 2,
    };
    mockResourcesApi.list.mockResolvedValue(mockData);

    const { result } = renderHook(() => useResources(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockData);
    expect(mockResourcesApi.list).toHaveBeenCalledWith({});
  });

  it("fetches resources with region filter", async () => {
    mockResourcesApi.list.mockResolvedValue({ items: [], total: 0 });

    const { result } = renderHook(
      () => useResources({ region: "us-south" }),
      { wrapper: createWrapper() }
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockResourcesApi.list).toHaveBeenCalledWith({
      region: "us-south",
    });
  });

  it("fetches resources with type filter", async () => {
    mockResourcesApi.list.mockResolvedValue({ items: [], total: 0 });

    const { result } = renderHook(
      () => useResources({ resource_type: "vsi" }),
      { wrapper: createWrapper() }
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockResourcesApi.list).toHaveBeenCalledWith({
      resource_type: "vsi",
    });
  });

  it("fetches unassigned resources", async () => {
    mockResourcesApi.list.mockResolvedValue({ items: [], total: 0 });

    const { result } = renderHook(
      () => useResources({ unassigned: true }),
      { wrapper: createWrapper() }
    );

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockResourcesApi.list).toHaveBeenCalledWith({ unassigned: true });
  });

  it("fetches resources with multiple filters", async () => {
    mockResourcesApi.list.mockResolvedValue({ items: [], total: 0 });

    const filters = {
      region: "us-south",
      resource_type: "vsi",
      application_id: "app-1",
      page: 2,
      page_size: 50,
    };
    const { result } = renderHook(() => useResources(filters), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockResourcesApi.list).toHaveBeenCalledWith(filters);
  });

  it("handles fetch error", async () => {
    mockResourcesApi.list.mockRejectedValue(new Error("Server error"));

    const { result } = renderHook(() => useResources(), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useResource", () => {
  it("fetches a single resource by id", async () => {
    const mockResource = {
      id: "res-1",
      name: "web-server-1",
      type: "vsi",
      region: "us-south",
    };
    mockResourcesApi.get.mockResolvedValue(mockResource);

    const { result } = renderHook(() => useResource("res-1"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResource);
    expect(mockResourcesApi.get).toHaveBeenCalledWith("res-1");
  });

  it("is disabled when id is empty string", async () => {
    const { result } = renderHook(() => useResource(""), {
      wrapper: createWrapper(),
    });

    expect(result.current.fetchStatus).toBe("idle");
    expect(mockResourcesApi.get).not.toHaveBeenCalled();
  });

  it("handles fetch error", async () => {
    mockResourcesApi.get.mockRejectedValue(new Error("Not found"));

    const { result } = renderHook(() => useResource("bad-id"), {
      wrapper: createWrapper(),
    });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useAssignResources", () => {
  it("assigns resources to an application", async () => {
    const mockResult = [
      { id: "res-1", application_id: "app-1" },
      { id: "res-2", application_id: "app-1" },
    ];
    mockApplicationsApi.assignResources.mockResolvedValue(mockResult);

    const { result } = renderHook(() => useAssignResources(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({
      appId: "app-1",
      resourceIds: ["res-1", "res-2"],
    });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(result.current.data).toEqual(mockResult);
    expect(mockApplicationsApi.assignResources).toHaveBeenCalledWith("app-1", [
      "res-1",
      "res-2",
    ]);
  });

  it("handles assignment error", async () => {
    mockApplicationsApi.assignResources.mockRejectedValue(
      new Error("Invalid resource")
    );

    const { result } = renderHook(() => useAssignResources(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ appId: "app-1", resourceIds: ["bad-id"] });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});

describe("useUnassignResource", () => {
  it("unassigns a resource from an application", async () => {
    mockApplicationsApi.unassignResource.mockResolvedValue(undefined);

    const { result } = renderHook(() => useUnassignResource(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ appId: "app-1", resourceId: "res-1" });

    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(mockApplicationsApi.unassignResource).toHaveBeenCalledWith(
      "app-1",
      "res-1"
    );
  });

  it("handles unassign error", async () => {
    mockApplicationsApi.unassignResource.mockRejectedValue(
      new Error("Not assigned")
    );

    const { result } = renderHook(() => useUnassignResource(), {
      wrapper: createWrapper(),
    });

    result.current.mutate({ appId: "app-1", resourceId: "res-1" });

    await waitFor(() => expect(result.current.isError).toBe(true));
  });
});
