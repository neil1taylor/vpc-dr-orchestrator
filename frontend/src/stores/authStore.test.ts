import { describe, it, expect, beforeEach } from "vitest";
import { useAuthStore } from "../stores/authStore";

describe("authStore", () => {
  beforeEach(() => {
    useAuthStore.setState({ token: null, user: null });
  });

  it("initial state has null token and user", () => {
    const state = useAuthStore.getState();
    expect(state.token).toBeNull();
    expect(state.user).toBeNull();
  });

  it("setAuth sets token and user", () => {
    const user = { id: "u1", email: "alice@example.com", name: "Alice", role: "admin" };
    useAuthStore.getState().setAuth("tok-123", user);

    const state = useAuthStore.getState();
    expect(state.token).toBe("tok-123");
    expect(state.user).toEqual(user);
  });

  it("logout clears token and user", () => {
    const user = { id: "u1", email: "alice@example.com", name: "Alice", role: "admin" };
    useAuthStore.getState().setAuth("tok-123", user);
    useAuthStore.getState().logout();

    const state = useAuthStore.getState();
    expect(state.token).toBeNull();
    expect(state.user).toBeNull();
  });

  it("setAuth then logout returns to initial state", () => {
    const user = { id: "u2", email: "bob@example.com", name: "Bob", role: "viewer" };
    useAuthStore.getState().setAuth("tok-456", user);

    // Verify auth was set
    expect(useAuthStore.getState().token).toBe("tok-456");
    expect(useAuthStore.getState().user).toEqual(user);

    // Logout
    useAuthStore.getState().logout();

    const state = useAuthStore.getState();
    expect(state.token).toBeNull();
    expect(state.user).toBeNull();
  });
});
