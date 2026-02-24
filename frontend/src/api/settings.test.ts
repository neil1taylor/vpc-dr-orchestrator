import { describe, it, expect, vi, beforeEach } from "vitest";
import apiClient from "./client";
import { settingsApi } from "./settings";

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

describe("settingsApi", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  describe("listAccounts", () => {
    it("sends GET /settings/accounts", async () => {
      const mockAccounts = [
        { id: "acc-1", name: "Production", ibm_cloud_account_id: "abc123" },
        { id: "acc-2", name: "Staging", ibm_cloud_account_id: "def456" },
      ];
      mockClient.get.mockResolvedValue({ data: mockAccounts });

      const result = await settingsApi.listAccounts();

      expect(mockClient.get).toHaveBeenCalledWith("/settings/accounts");
      expect(result).toEqual(mockAccounts);
    });
  });

  describe("connectAccount", () => {
    it("sends POST /settings/accounts with account data", async () => {
      const accountData = {
        name: "New Account",
        ibm_cloud_account_id: "xyz789",
        api_key: "secret-api-key",
      };
      const mockResponse = { id: "acc-3", ...accountData };
      mockClient.post.mockResolvedValue({ data: mockResponse });

      const result = await settingsApi.connectAccount(accountData);

      expect(mockClient.post).toHaveBeenCalledWith("/settings/accounts", accountData);
      expect(result).toEqual(mockResponse);
    });
  });

  describe("listRegions", () => {
    it("sends GET /settings/regions", async () => {
      const mockRegions = [
        { id: "us-south", name: "Dallas" },
        { id: "us-east", name: "Washington DC" },
        { id: "eu-gb", name: "London" },
      ];
      mockClient.get.mockResolvedValue({ data: mockRegions });

      const result = await settingsApi.listRegions();

      expect(mockClient.get).toHaveBeenCalledWith("/settings/regions");
      expect(result).toEqual(mockRegions);
    });
  });
});
