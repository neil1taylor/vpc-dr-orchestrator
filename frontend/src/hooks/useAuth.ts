import { useAuthStore } from "../stores/authStore";

export function useAuth() {
  const { user, token, setAuth, logout } = useAuthStore();

  return {
    user,
    isAuthenticated: !!token,
    login: setAuth,
    logout,
  };
}
