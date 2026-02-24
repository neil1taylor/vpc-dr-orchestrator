import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { replicationApi } from "./replication";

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

describe("replicationApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("listStatus", () => {
    it("sends GET /replication", async () => {
      const mockStatuses = [
        { application_id: "app-1", status: "active" },
        { application_id: "app-2", status: "paused" },
      ];
      mockClient.get.mockResolvedValue({ data: mockStatuses });

      const result = await replicationApi.listStatus();

      expect(mockClient.get).toHaveBeenCalledWith("/replication");
      expect(result).toEqual(mockStatuses);
    });
  });

  describe("getStatus", () => {
    it("sends GET /replication/{appId}", async () => {
      const mockStatus = { application_id: "app-1", status: "active", last_snapshot: "2026-01-01" };
      mockClient.get.mockResolvedValue({ data: mockStatus });

      const result = await replicationApi.getStatus("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/replication/app-1");
      expect(result).toEqual(mockStatus);
    });
  });

  describe("createSchedule", () => {
    it("sends POST /replication/schedules with application_id", async () => {
      const mockSchedule = { id: "sched-1", application_id: "app-1", cron: "0 * * * *" };
      mockClient.post.mockResolvedValue({ data: mockSchedule });

      const result = await replicationApi.createSchedule("app-1");

      expect(mockClient.post).toHaveBeenCalledWith("/replication/schedules", {
        application_id: "app-1",
      });
      expect(result).toEqual(mockSchedule);
    });
  });

  describe("takeSnapshot", () => {
    it("sends POST /replication/snapshots with application_id", async () => {
      const mockSnapshots = [
        { id: "snap-1", resource_id: "res-1", status: "creating" },
      ];
      mockClient.post.mockResolvedValue({ data: mockSnapshots });

      const result = await replicationApi.takeSnapshot("app-1");

      expect(mockClient.post).toHaveBeenCalledWith("/replication/snapshots", {
        application_id: "app-1",
      });
      expect(result).toEqual(mockSnapshots);
    });
  });

  describe("copyCrossRegion", () => {
    it("sends POST /replication/{appId}/copy-cross-region", async () => {
      const mockCopies = [
        { id: "snap-1", status: "copying", target_region: "us-east" },
      ];
      mockClient.post.mockResolvedValue({ data: mockCopies });

      const result = await replicationApi.copyCrossRegion("app-1");

      expect(mockClient.post).toHaveBeenCalledWith("/replication/app-1/copy-cross-region");
      expect(result).toEqual(mockCopies);
    });
  });
});
