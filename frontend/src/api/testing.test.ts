import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { testingApi } from "./testing";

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

describe("testingApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("listTests", () => {
    it("sends GET /tests without application_id when none provided", async () => {
      const mockTests = [{ id: "test-1", status: "completed" }];
      mockClient.get.mockResolvedValue({ data: mockTests });

      const result = await testingApi.listTests();

      expect(mockClient.get).toHaveBeenCalledWith("/tests", { params: {} });
      expect(result).toEqual(mockTests);
    });

    it("sends GET /tests with application_id filter", async () => {
      const mockTests = [{ id: "test-1", application_id: "app-1" }];
      mockClient.get.mockResolvedValue({ data: mockTests });

      const result = await testingApi.listTests("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/tests", {
        params: { application_id: "app-1" },
      });
      expect(result).toEqual(mockTests);
    });
  });

  describe("runSandboxTest", () => {
    it("sends POST /tests/sandbox with application_id", async () => {
      const mockTest = { id: "test-new", status: "running", application_id: "app-1" };
      mockClient.post.mockResolvedValue({ data: mockTest });

      const result = await testingApi.runSandboxTest("app-1");

      expect(mockClient.post).toHaveBeenCalledWith("/tests/sandbox", {
        application_id: "app-1",
      });
      expect(result).toEqual(mockTest);
    });
  });

  describe("getTest", () => {
    it("sends GET /tests/{testId}", async () => {
      const mockTest = { id: "test-1", status: "completed", score: 95 };
      mockClient.get.mockResolvedValue({ data: mockTest });

      const result = await testingApi.getTest("test-1");

      expect(mockClient.get).toHaveBeenCalledWith("/tests/test-1");
      expect(result).toEqual(mockTest);
    });
  });

  describe("listSchedules", () => {
    it("sends GET /tests/schedules", async () => {
      const mockSchedules = [
        { id: "sched-1", application_id: "app-1", frequency: "weekly" },
      ];
      mockClient.get.mockResolvedValue({ data: mockSchedules });

      const result = await testingApi.listSchedules();

      expect(mockClient.get).toHaveBeenCalledWith("/tests/schedules");
      expect(result).toEqual(mockSchedules);
    });
  });

  describe("createSchedule", () => {
    it("sends POST /tests/schedules with schedule data", async () => {
      const scheduleData = { application_id: "app-1", frequency: "weekly" };
      const mockSchedule = { id: "sched-new", ...scheduleData, enabled: true };
      mockClient.post.mockResolvedValue({ data: mockSchedule });

      const result = await testingApi.createSchedule(scheduleData);

      expect(mockClient.post).toHaveBeenCalledWith("/tests/schedules", scheduleData);
      expect(result).toEqual(mockSchedule);
    });
  });

  describe("updateSchedule", () => {
    it("sends PATCH /tests/schedules/{scheduleId} with frequency update", async () => {
      const updateData = { frequency: "daily" };
      const mockSchedule = { id: "sched-1", frequency: "daily", enabled: true };
      mockClient.patch.mockResolvedValue({ data: mockSchedule });

      const result = await testingApi.updateSchedule("sched-1", updateData);

      expect(mockClient.patch).toHaveBeenCalledWith("/tests/schedules/sched-1", updateData);
      expect(result).toEqual(mockSchedule);
    });

    it("sends PATCH /tests/schedules/{scheduleId} with enabled toggle", async () => {
      const updateData = { enabled: false };
      const mockSchedule = { id: "sched-1", frequency: "weekly", enabled: false };
      mockClient.patch.mockResolvedValue({ data: mockSchedule });

      const result = await testingApi.updateSchedule("sched-1", updateData);

      expect(mockClient.patch).toHaveBeenCalledWith("/tests/schedules/sched-1", updateData);
      expect(result).toEqual(mockSchedule);
    });
  });

  describe("deleteSchedule", () => {
    it("sends DELETE /tests/schedules/{scheduleId}", async () => {
      mockClient.delete.mockResolvedValue({ data: null });

      const result = await testingApi.deleteSchedule("sched-1");

      expect(mockClient.delete).toHaveBeenCalledWith("/tests/schedules/sched-1");
      expect(result).toBeNull();
    });
  });

  describe("startDrill", () => {
    it("sends POST /tests/drills with application_id", async () => {
      const mockDrill = { id: "drill-1", status: "in_progress", application_id: "app-1" };
      mockClient.post.mockResolvedValue({ data: mockDrill });

      const result = await testingApi.startDrill("app-1");

      expect(mockClient.post).toHaveBeenCalledWith("/tests/drills", {
        application_id: "app-1",
      });
      expect(result).toEqual(mockDrill);
    });
  });

  describe("getDrillStatus", () => {
    it("sends GET /tests/drills/{drillId}", async () => {
      const mockDrill = { id: "drill-1", status: "waiting_confirmation", current_step: "validate" };
      mockClient.get.mockResolvedValue({ data: mockDrill });

      const result = await testingApi.getDrillStatus("drill-1");

      expect(mockClient.get).toHaveBeenCalledWith("/tests/drills/drill-1");
      expect(result).toEqual(mockDrill);
    });
  });

  describe("confirmDrillStep", () => {
    it("sends POST /tests/drills/{drillId}/confirm with step", async () => {
      const mockDrill = { id: "drill-1", status: "in_progress", current_step: "failover" };
      mockClient.post.mockResolvedValue({ data: mockDrill });

      const result = await testingApi.confirmDrillStep("drill-1", "validate");

      expect(mockClient.post).toHaveBeenCalledWith("/tests/drills/drill-1/confirm", {
        step: "validate",
      });
      expect(result).toEqual(mockDrill);
    });
  });

  describe("cancelDrill", () => {
    it("sends POST /tests/drills/{drillId}/cancel", async () => {
      const mockDrill = { id: "drill-1", status: "cancelled" };
      mockClient.post.mockResolvedValue({ data: mockDrill });

      const result = await testingApi.cancelDrill("drill-1");

      expect(mockClient.post).toHaveBeenCalledWith("/tests/drills/drill-1/cancel");
      expect(result).toEqual(mockDrill);
    });
  });
});
