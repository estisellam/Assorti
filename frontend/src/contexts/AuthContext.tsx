import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import * as authService from "../services/authService";
import { getApiErrorMessage, setUnauthorizedHandler } from "../services/http";
import type {
  ChangePasswordPayload,
  InviteCreatedResponse,
  LoginRequest,
  RegisterRequest,
  StylePreferencesPayload,
  UpdateProfilePayload,
  User,
} from "../types/auth";
import { clearImageToken, refreshImageToken } from "../utils/imageToken";
import { isTokenExpired, tokenStorage } from "../utils/token";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isInitializing: boolean;
  login: (payload: LoginRequest) => Promise<void>;
  register: (payload: RegisterRequest) => Promise<void>;
  registerWithInvite: (token: string, payload: RegisterRequest) => Promise<void>;
  createInvite: () => Promise<InviteCreatedResponse>;
  acceptTerms: () => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<User>;
  updateProfile: (payload: UpdateProfilePayload) => Promise<User>;
  updateStylePreferences: (payload: StylePreferencesPayload) => Promise<User>;
  changePassword: (payload: ChangePasswordPayload) => Promise<void>;
  deleteAccount: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

interface AuthProviderProps {
  children: ReactNode;
}

export function AuthProvider({ children }: AuthProviderProps) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(() => tokenStorage.get());
  const [isInitializing, setIsInitializing] = useState(true);

  const logout = useCallback(() => {
    tokenStorage.clear();
    clearImageToken();
    setToken(null);
    setUser(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    return () => setUnauthorizedHandler(null);
  }, [logout]);

  useEffect(() => {
    let isMounted = true;

    async function restoreSession(): Promise<void> {
      const savedToken = tokenStorage.get();

      if (!savedToken || isTokenExpired(savedToken)) {
        logout();
        if (isMounted) {
          setIsInitializing(false);
        }
        return;
      }

      try {
        const [currentUser] = await Promise.all([authService.getMe(), refreshImageToken()]);
        if (isMounted) {
          setUser(currentUser);
          setToken(savedToken);
        }
      } catch {
        logout();
      } finally {
        if (isMounted) {
          setIsInitializing(false);
        }
      }
    }

    void restoreSession();

    return () => {
      isMounted = false;
    };
  }, [logout]);

  const handleLogin = useCallback(async (payload: LoginRequest) => {
    try {
      const response = await authService.login(payload);
      tokenStorage.set(response.access_token);
      setToken(response.access_token);
      const [currentUser] = await Promise.all([authService.getMe(), refreshImageToken()]);
      setUser(currentUser);
    } catch (error) {
      throw new Error(getApiErrorMessage(error));
    }
  }, []);

  const handleRegister = useCallback(async (payload: RegisterRequest) => {
    await authService.register(payload);
    try {
      await handleLogin({ email: payload.email, password: payload.password });
    } catch {
      throw new Error("Your account was created, but automatic sign-in failed. Please sign in.");
    }
  }, [handleLogin]);

  const handleRegisterWithInvite = useCallback(async (token: string, payload: RegisterRequest) => {
    await authService.registerWithInvite(token, payload);
    try {
      await handleLogin({ email: payload.email, password: payload.password });
    } catch {
      throw new Error("Your account was created, but automatic sign-in failed. Please sign in.");
    }
  }, [handleLogin]);

  const createInvite = useCallback(async (): Promise<InviteCreatedResponse> => {
    try {
      return await authService.createInvite();
    } catch (error) {
      throw new Error(getApiErrorMessage(error));
    }
  }, []);

  const acceptTerms = useCallback(async (): Promise<void> => {
    try {
      const updatedUser = await authService.acceptTerms();
      setUser(updatedUser);
    } catch (error) {
      throw new Error(getApiErrorMessage(error));
    }
  }, []);

  const refreshUser = useCallback(async (): Promise<User> => {
    const currentUser = await authService.getMe();
    setUser(currentUser);
    return currentUser;
  }, []);

  const updateProfile = useCallback(async (payload: UpdateProfilePayload): Promise<User> => {
    try {
      const updatedUser = await authService.updateProfile(payload);
      setUser(updatedUser);
      return updatedUser;
    } catch (error) {
      throw new Error(getApiErrorMessage(error));
    }
  }, []);

  const updateStylePreferences = useCallback(
    async (payload: StylePreferencesPayload): Promise<User> => {
      try {
        const updatedUser = await authService.updateStylePreferences(payload);
        setUser(updatedUser);
        return updatedUser;
      } catch (error) {
        throw new Error(getApiErrorMessage(error));
      }
    },
    [],
  );

  const changePassword = useCallback(async (payload: ChangePasswordPayload): Promise<void> => {
    try {
      await authService.changePassword(payload);
    } catch (error) {
      throw new Error(getApiErrorMessage(error));
    }
  }, []);

  const deleteAccount = useCallback(async (): Promise<void> => {
    try {
      await authService.deleteAccount();
    } catch (error) {
      throw new Error(getApiErrorMessage(error));
    }
    logout();
  }, [logout]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      isAuthenticated: Boolean(user && token),
      isInitializing,
      login: handleLogin,
      register: handleRegister,
      registerWithInvite: handleRegisterWithInvite,
      createInvite,
      acceptTerms,
      logout,
      refreshUser,
      updateProfile,
      updateStylePreferences,
      changePassword,
      deleteAccount,
    }),
    [
      changePassword,
      deleteAccount,
      acceptTerms,
      createInvite,
      handleLogin,
      handleRegister,
      handleRegisterWithInvite,
      isInitializing,
      logout,
      refreshUser,
      token,
      updateProfile,
      updateStylePreferences,
      user,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used within AuthProvider.");
  }

  return context;
}
