import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { runbooksApi } from "./runbooks";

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

describe("runbooksApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("list", () => {
    it("sends GET /runbooks without application_id when none provided", async () => {
      const mockRunbooks = [
        { id: "rb-1", name: "Recovery Runbook A" },
        { id: "rb-2", name: "Recovery Runbook B" },
      ];
      mockClient.get.mockResolvedValue({ data: mockRunbooks });

      const result = await runbooksApi.list();

      expect(mockClient.get).toHaveBeenCalledWith("/runbooks", { params: {} });
      expect(result).toEqual(mockRunbooks);
    });

    it("sends GET /runbooks with application_id filter", async () => {
      const mockRunbooks = [{ id: "rb-1", name: "App Recovery", application_id: "app-1" }];
      mockClient.get.mockResolvedValue({ data: mockRunbooks });

      const result = await runbooksApi.list("app-1");

      expect(mockClient.get).toHaveBeenCalledWith("/runbooks", {
        params: { application_id: "app-1" },
      });
      expect(result).toEqual(mockRunbooks);
    });
  });

  describe("get", () => {
    it("sends GET /runbooks/{runbookId}", async () => {
      const mockRunbook = {
        id: "rb-1",
        name: "Recovery Runbook",
        steps: [{ id: "step-1", action: "snapshot" }],
      };
      mockClient.get.mockResolvedValue({ data: mockRunbook });

      const result = await runbooksApi.get("rb-1");

      expect(mockClient.get).toHaveBeenCalledWith("/runbooks/rb-1");
      expect(result).toEqual(mockRunbook);
    });
  });

  describe("create", () => {
    it("sends POST /runbooks with runbook data", async () => {
      const createData = {
        name: "New Runbook",
        application_id: "app-1",
        steps: [],
      };
      const mockRunbook = { id: "rb-new", ...createData };
      mockClient.post.mockResolvedValue({ data: mockRunbook });

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const result = await runbooksApi.create(createData as any);

      expect(mockClient.post).toHaveBeenCalledWith("/runbooks", createData);
      expect(result).toEqual(mockRunbook);
    });
  });

  describe("update", () => {
    it("sends PATCH /runbooks/{runbookId} with update data", async () => {
      const updateData = { name: "Updated Runbook Name" };
      const mockRunbook = { id: "rb-1", name: "Updated Runbook Name" };
      mockClient.patch.mockResolvedValue({ data: mockRunbook });

      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const result = await runbooksApi.update("rb-1", updateData as any);

      expect(mockClient.patch).toHaveBeenCalledWith("/runbooks/rb-1", updateData);
      expect(result).toEqual(mockRunbook);
    });
  });

  describe("delete", () => {
    it("sends DELETE /runbooks/{runbookId}", async () => {
      mockClient.delete.mockResolvedValue({ data: null });

      const result = await runbooksApi.delete("rb-1");

      expect(mockClient.delete).toHaveBeenCalledWith("/runbooks/rb-1");
      expect(result).toBeNull();
    });
  });

  describe("listSteps", () => {
    it("sends GET /runbook-steps", async () => {
      const mockSteps = [
        { id: "step-1", name: "Take Snapshot", type: "snapshot" },
        { id: "step-2", name: "Copy Cross-Region", type: "copy" },
        { id: "step-3", name: "Provision VPC", type: "provision" },
      ];
      mockClient.get.mockResolvedValue({ data: mockSteps });

      const result = await runbooksApi.listSteps();

      expect(mockClient.get).toHaveBeenCalledWith("/runbook-steps");
      expect(result).toEqual(mockSteps);
    });
  });
});
