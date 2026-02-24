import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { resourcesApi } from "./resources";
import type { ResourceFilters } from "./resources";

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

describe("resourcesApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("list", () => {
    it("sends GET /resources with default empty params", async () => {
      const mockData = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list();

      expect(mockClient.get).toHaveBeenCalledWith("/resources", { params: {} });
      expect(result).toEqual(mockData);
    });

    it("sends GET /resources with pagination params", async () => {
      const filters: ResourceFilters = { page: 2, page_size: 50 };
      const mockData = { items: [{ id: "res-1" }], total: 1 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list(filters);

      expect(mockClient.get).toHaveBeenCalledWith("/resources", {
        params: { page: 2, page_size: 50 },
      });
      expect(result).toEqual(mockData);
    });

    it("sends GET /resources with region filter", async () => {
      const filters: ResourceFilters = { region: "us-south" };
      const mockData = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list(filters);

      expect(mockClient.get).toHaveBeenCalledWith("/resources", {
        params: { region: "us-south" },
      });
      expect(result).toEqual(mockData);
    });

    it("sends GET /resources with resource_type filter", async () => {
      const filters: ResourceFilters = { resource_type: "vsi" };
      const mockData = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list(filters);

      expect(mockClient.get).toHaveBeenCalledWith("/resources", {
        params: { resource_type: "vsi" },
      });
      expect(result).toEqual(mockData);
    });

    it("sends GET /resources with vpc_id filter", async () => {
      const filters: ResourceFilters = { vpc_id: "vpc-123" };
      const mockData = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list(filters);

      expect(mockClient.get).toHaveBeenCalledWith("/resources", {
        params: { vpc_id: "vpc-123" },
      });
      expect(result).toEqual(mockData);
    });

    it("sends GET /resources with account_id filter", async () => {
      const filters: ResourceFilters = { account_id: "acc-456" };
      const mockData = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list(filters);

      expect(mockClient.get).toHaveBeenCalledWith("/resources", {
        params: { account_id: "acc-456" },
      });
      expect(result).toEqual(mockData);
    });

    it("sends GET /resources with application_id filter", async () => {
      const filters: ResourceFilters = { application_id: "app-789" };
      const mockData = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list(filters);

      expect(mockClient.get).toHaveBeenCalledWith("/resources", {
        params: { application_id: "app-789" },
      });
      expect(result).toEqual(mockData);
    });

    it("sends GET /resources with unassigned filter", async () => {
      const filters: ResourceFilters = { unassigned: true };
      const mockData = { items: [], total: 0 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list(filters);

      expect(mockClient.get).toHaveBeenCalledWith("/resources", {
        params: { unassigned: true },
      });
      expect(result).toEqual(mockData);
    });

    it("sends GET /resources with multiple filters combined", async () => {
      const filters: ResourceFilters = {
        page: 1,
        page_size: 10,
        region: "us-south",
        resource_type: "vsi",
        unassigned: true,
      };
      const mockData = { items: [{ id: "res-1" }], total: 1 };
      mockClient.get.mockResolvedValue({ data: mockData });

      const result = await resourcesApi.list(filters);

      expect(mockClient.get).toHaveBeenCalledWith("/resources", {
        params: filters,
      });
      expect(result).toEqual(mockData);
    });
  });

  describe("get", () => {
    it("sends GET /resources/{id}", async () => {
      const mockResource = {
        id: "res-1",
        name: "web-server-01",
        resource_type: "vsi",
        region: "us-south",
      };
      mockClient.get.mockResolvedValue({ data: mockResource });

      const result = await resourcesApi.get("res-1");

      expect(mockClient.get).toHaveBeenCalledWith("/resources/res-1");
      expect(result).toEqual(mockResource);
    });
  });
});
