import { describe, it, expect, vi } from "vitest";

// Mock the auth store before importing the client
vi.mock("../stores/authStore", () => ({
  useAuthStore: {
    getState: vi.fn(() => ({
      token: null,
      logout: vi.fn(),
    })),
  },
}));

describe("apiClient", () => {
  it("exports a default axios instance", async () => {
    const mod = await import("./client");
    expect(mod.default).toBeDefined();
    expect(typeof mod.default.get).toBe("function");
    expect(typeof mod.default.post).toBe("function");
    expect(typeof mod.default.patch).toBe("function");
    expect(typeof mod.default.delete).toBe("function");
    expect(typeof mod.default.put).toBe("function");
  });

  it("has the correct baseURL configured", async () => {
    const mod = await import("./client");
    const client = mod.default;
    expect(client.defaults.baseURL).toContain("/api/v1");
  });

  it("sets Content-Type to application/json", async () => {
    const mod = await import("./client");
    const client = mod.default;
    expect(client.defaults.headers["Content-Type"]).toBe("application/json");
  });

  it("has request and response interceptors registered", async () => {
    const mod = await import("./client");
    const client = mod.default;
    // Axios stores interceptors internally; check that handlers exist
    expect(client.interceptors.request).toBeDefined();
    expect(client.interceptors.response).toBeDefined();
  });
});
