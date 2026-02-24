import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { agentsApi } from "./agents";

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

describe("agentsApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("list", () => {
    it("sends GET /agents", async () => {
      const mockAgents = [
        { id: "agent-1", name: "Agent Source", status: "online" },
        { id: "agent-2", name: "Agent Target", status: "offline" },
      ];
      mockClient.get.mockResolvedValue({ data: mockAgents });

      const result = await agentsApi.list();

      expect(mockClient.get).toHaveBeenCalledWith("/agents");
      expect(result).toEqual(mockAgents);
    });

    it("returns an empty array when no agents exist", async () => {
      mockClient.get.mockResolvedValue({ data: [] });

      const result = await agentsApi.list();

      expect(mockClient.get).toHaveBeenCalledWith("/agents");
      expect(result).toEqual([]);
    });
  });

  describe("get", () => {
    it("sends GET /agents/{id}", async () => {
      const mockAgent = {
        id: "agent-1",
        name: "Agent Source",
        status: "online",
        vpc_id: "vpc-123",
        region: "us-south",
      };
      mockClient.get.mockResolvedValue({ data: mockAgent });

      const result = await agentsApi.get("agent-1");

      expect(mockClient.get).toHaveBeenCalledWith("/agents/agent-1");
      expect(result).toEqual(mockAgent);
    });
  });
});
