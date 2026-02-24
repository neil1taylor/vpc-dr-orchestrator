import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { k8sApi } from "./k8s";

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

describe("k8sApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("listClusters", () => {
    it("sends GET /applications/{applicationId}/k8s/clusters", async () => {
      const mockClusters = [
        { id: "cluster-1", name: "prod-cluster", status: "running" },
        { id: "cluster-2", name: "staging-cluster", status: "running" },
      ];
      mockClient.get.mockResolvedValue({ data: mockClusters });

      const result = await k8sApi.listClusters("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/applications/app-1/k8s/clusters");
      expect(result).toEqual(mockClusters);
    });

    it("returns empty array when no clusters found", async () => {
      mockClient.get.mockResolvedValue({ data: [] });

      const result = await k8sApi.listClusters("app-no-k8s");

      expect(mockClient.get).toHaveBeenCalledWith("/applications/app-no-k8s/k8s/clusters");
      expect(result).toEqual([]);
    });
  });

  describe("discoverClusters", () => {
    it("sends POST /applications/{applicationId}/k8s/discover", async () => {
      const mockDiscovered = [
        { id: "cluster-new", name: "discovered-cluster", status: "discovered" },
      ];
      mockClient.post.mockResolvedValue({ data: mockDiscovered });

      const result = await k8sApi.discoverClusters("app-1");

      expect(mockClient.post).toHaveBeenCalledWith("/applications/app-1/k8s/discover");
      expect(result).toEqual(mockDiscovered);
    });
  });

  describe("backupCluster", () => {
    it("sends POST /applications/{applicationId}/k8s/clusters/{clusterId}/backup", async () => {
      const mockBackup = {
        id: "backup-1",
        cluster_id: "cluster-1",
        status: "in_progress",
        created_at: "2026-02-24T10:00:00Z",
      };
      mockClient.post.mockResolvedValue({ data: mockBackup });

      const result = await k8sApi.backupCluster("app-1", "cluster-1");

      expect(mockClient.post).toHaveBeenCalledWith(
        "/applications/app-1/k8s/clusters/cluster-1/backup",
      );
      expect(result).toEqual(mockBackup);
    });
  });

  describe("listBackups", () => {
    it("sends GET /applications/{applicationId}/k8s/backups", async () => {
      const mockBackups = [
        { id: "backup-1", cluster_id: "cluster-1", status: "completed" },
        { id: "backup-2", cluster_id: "cluster-1", status: "completed" },
      ];
      mockClient.get.mockResolvedValue({ data: mockBackups });

      const result = await k8sApi.listBackups("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/applications/app-1/k8s/backups");
      expect(result).toEqual(mockBackups);
    });

    it("returns empty array when no backups exist", async () => {
      mockClient.get.mockResolvedValue({ data: [] });

      const result = await k8sApi.listBackups("app-new");

      expect(mockClient.get).toHaveBeenCalledWith("/applications/app-new/k8s/backups");
      expect(result).toEqual([]);
    });
  });
});
