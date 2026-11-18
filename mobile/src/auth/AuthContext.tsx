import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { authService, type LoginPayload, type RegisterPayload } from "../api/authService";
import { clearWardrobeItemsCache } from "../api";
import { ApiError, apiClient } from "../api/client";
import type { ProfileUpdatePayload, UserProfile } from "../api/types";

type AuthContextValue = {
  user: UserProfile | null;
  isLoading: boolean;
  sessionNotice: string | null;
  isAuthenticated: boolean;
  login: (payload: LoginPayload) => Promise<void>;
  register: (payload: RegisterPayload) => Promise<void>;
  logout: () => Promise<void>;
  updateProfile: (payload: ProfileUpdatePayload) => Promise<void>;
  uploadAvatar: (formData: FormData) => Promise<void>;
  deleteAvatar: () => Promise<void>;
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>;
  deleteAccount: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const restored = await authService.restoreSession();
        if (mounted) setUser(restored);
      } catch (error) {
        // Storage failures must not strand startup on a spinner or leak errors.
        if (mounted) {
          setUser(null);
          const code = error instanceof ApiError ? error.code : undefined;
          setSessionNotice(code === "NETWORK_ERROR" ? "errors.network" : code === "TIMEOUT" ? "errors.timeout" : code === "SERVER_UNAVAILABLE" ? "errors.unavailable" : "auth.restoreFailed");
        }
      } finally {
        if (mounted) setIsLoading(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  const logout = useCallback(async () => {
    setSessionNotice(null);
    clearWardrobeItemsCache();
    try {
      await authService.logout();
    } finally {
      clearWardrobeItemsCache();
      setUser(null);
    }
  }, []);

  useEffect(() => {
    apiClient.setOnAuthenticationFailure(() => {
      void logout().catch(() => { /* Session is already cleared in memory. */ });
      setSessionNotice("errors.auth");
    });
    return () => {
      apiClient.setOnAuthenticationFailure(null);
    };
  }, [logout]);

  const login = useCallback(async (payload: LoginPayload) => {
    setSessionNotice(null);
    clearWardrobeItemsCache();
    const profile = await authService.login(payload);
    clearWardrobeItemsCache();
    setUser(profile);
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    setSessionNotice(null);
    clearWardrobeItemsCache();
    const profile = await authService.register(payload);
    clearWardrobeItemsCache();
    setUser(profile);
  }, []);

  const updateProfile = useCallback(async (payload: ProfileUpdatePayload) => {
    const profile = await authService.updateProfile(payload);
    setUser(profile);
  }, []);

  const uploadAvatar = useCallback(async (formData: FormData) => {
    const profile = await authService.uploadAvatar(formData);
    setUser(profile);
  }, []);

  const deleteAvatar = useCallback(async () => {
    const profile = await authService.deleteAvatar();
    setUser(profile);
  }, []);

  const changePassword = useCallback(async (currentPassword: string, newPassword: string) => {
    await authService.changePassword(currentPassword, newPassword);
  }, []);

  const deleteAccount = useCallback(async () => {
    clearWardrobeItemsCache();
    await authService.deleteAccount();
    clearWardrobeItemsCache();
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({
      user,
      isLoading,
      sessionNotice,
      isAuthenticated: user !== null,
      login,
      register,
      logout,
      updateProfile,
      uploadAvatar,
      deleteAvatar,
      changePassword,
      deleteAccount,
    }),
    [user, isLoading, sessionNotice, login, register, logout, updateProfile, uploadAvatar, deleteAvatar, changePassword, deleteAccount],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
