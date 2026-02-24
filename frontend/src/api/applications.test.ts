import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { applicationsApi } from "./applications";

vi.mock("./client", () => ({
  default: {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
    put: vi.fn(),
  },
}));

const mockClient = apiClient as unknown as Record<string, ReturnType<typeof vi.fn>>;

describe("applicationsApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("list", () => {
    it("sends GET /applications with default pagination", async () => {
      const mockData = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await applicationsApi.list();

      expect(mockClient.get).toHaveBeenCalledWith("/applications", {
        params: { page: 1, page_size: 20 },
      });
      expect(result).toEqual(mockData);
    });

    it("sends GET /applications with custom pagination", async () => {
      const mockData = { items: [{ id: "app-1" }], total: 1 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await applicationsApi.list(2, 50);

      expect(mockClient.get).toHaveBeenCalledWith("/applications", {
        params: { page: 2, page_size: 50 },
      });
      expect(result).toEqual(mockData);
    });
  });

  describe("get", () => {
    it("sends GET /applications/{id}", async () => {
      const mockApp = { id: "app-123", name: "My App" };
      mockClient.get.mockResolvedValue({ data: mockApp });

      const result = await applicationsApi.get("app-123");

      expect(mockClient.get).toHaveBeenCalledWith("/applications/app-123");
      expect(result).toEqual(mockApp);
    });
  });

  describe("create", () => {
    it("sends POST /applications with data", async () => {
      const createData = { name: "New App", tier: "essential" };
      const mockResponse = { id: "app-new", ...createData };
      mockClient.post.mockResolvedValue({ data: mockResponse });

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const result = await applicationsApi.create(createData as any);

      expect(mockClient.post).toHaveBeenCalledWith("/applications", createData);
      expect(result).toEqual(mockResponse);
    });
  });

  describe("update", () => {
    it("sends PATCH /applications/{id} with data", async () => {
      const updateData = { name: "Updated App" };
      const mockResponse = { id: "app-123", name: "Updated App" };
      mockClient.patch.mockResolvedValue({ data: mockResponse });

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const result = await applicationsApi.update("app-123", updateData as any);

      expect(mockClient.patch).toHaveBeenCalledWith("/applications/app-123", updateData);
      expect(result).toEqual(mockResponse);
    });
  });

  describe("delete", () => {
    it("sends DELETE /applications/{id}", async () => {
      mockClient.delete.mockResolvedValue({ data: null });

      const result = await applicationsApi.delete("app-123");

      expect(mockClient.delete).toHaveBeenCalledWith("/applications/app-123");
      expect(result).toBeNull();
    });
  });

  describe("assignResources", () => {
    it("sends POST /applications/{appId}/resources with resource_ids", async () => {
      const resourceIds = ["res-1", "res-2", "res-3"];
      const mockResources = [
        { id: "res-1", name: "VSI 1" },
        { id: "res-2", name: "VSI 2" },
        { id: "res-3", name: "VSI 3" },
      ];
      mockClient.post.mockResolvedValue({ data: mockResources });

      const result = await applicationsApi.assignResources("app-123", resourceIds);

      expect(mockClient.post).toHaveBeenCalledWith("/applications/app-123/resources", {
        resource_ids: resourceIds,
      });
      expect(result).toEqual(mockResources);
    });
  });

  describe("unassignResource", () => {
    it("sends DELETE /applications/{appId}/resources/{resourceId}", async () => {
      mockClient.delete.mockResolvedValue({ data: null });

      const result = await applicationsApi.unassignResource("app-123", "res-456");

      expect(mockClient.delete).toHaveBeenCalledWith("/applications/app-123/resources/res-456");
      expect(result).toBeNull();
    });
  });
});
