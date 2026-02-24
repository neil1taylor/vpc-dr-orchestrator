import { describe, it, expect, beforeEach } from "vitest";
import { renderHook, act } from "@testing-library/react";
import { useAuth } from "./useAuth";
import { useAuthStore } from "../stores/authStore";

beforeEach(() => {
  // Reset zustand store between tests
  const { logout } = useAuthStore.getState();
  logout();
});

describe("useAuth", () => {
  it("returns isAuthenticated false initially", () => {
    const { result } = renderHook(() => useAuth());

    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.user).toBeNull();
  });

  it("returns isAuthenticated true after login", () => {
    const { result } = renderHook(() => useAuth());

    act(() => {
      result.current.login("test-token", {
        id: "user-1",
        email: "test@example.com",
        name: "Test User",
        role: "admin",
      });
    });

    expect(result.current.isAuthenticated).toBe(true);
    expect(result.current.user).toEqual({
      id: "user-1",
      email: "test@example.com",
      name: "Test User",
      role: "admin",
    });
  });

  it("returns isAuthenticated false after logout", () => {
    const { result } = renderHook(() => useAuth());

    act(() => {
      result.current.login("test-token", {
        id: "user-1",
        email: "test@example.com",
        name: "Test User",
        role: "admin",
      });
    });

    expect(result.current.isAuthenticated).toBe(true);

    act(() => {
      result.current.logout();
    });

    expect(result.current.isAuthenticated).toBe(false);
    expect(result.current.user).toBeNull();
  });

  it("exposes the user object from the store", () => {
    const { result } = renderHook(() => useAuth());

    const testUser = {
      id: "user-2",
      email: "admin@example.com",
      name: "Admin User",
      role: "operator",
    };

    act(() => {
      result.current.login("another-token", testUser);
    });

    expect(result.current.user).toEqual(testUser);
  });

  it("reflects store changes across multiple hook instances", () => {
    const { result: hook1 } = renderHook(() => useAuth());
    const { result: hook2 } = renderHook(() => useAuth());

    act(() => {
      hook1.current.login("shared-token", {
        id: "user-1",
        email: "shared@example.com",
        name: "Shared",
        role: "admin",
      });
    });

    expect(hook2.current.isAuthenticated).toBe(true);
    expect(hook2.current.user?.email).toBe("shared@example.com");
  });
});
