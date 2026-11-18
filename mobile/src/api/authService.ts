import * as SecureStore from "expo-secure-store";
import i18n from "../locales/i18n";

import { ApiError, apiClient } from "./client";
import { AUTH_REQUEST_TIMEOUT_MS } from "./config";
import type { ProfileUpdatePayload, TokenResponse, UserProfile } from "./types";

const TOKEN_KEY = "assorti_access_token";
const USER_KEY = "assorti_user_profile";

export type LoginPayload = {
  email: string;
  password: string;
};

export type RegisterPayload = {
  email: string;
  password: string;
  display_name: string;
};

export const authService = {
  async login(payload: LoginPayload): Promise<UserProfile> {
    const tokenResponse = await apiClient.post<TokenResponse>("/auth/login", payload, AUTH_REQUEST_TIMEOUT_MS);
    await SecureStore.setItemAsync(TOKEN_KEY, tokenResponse.access_token);
    apiClient.setToken(tokenResponse.access_token);
    const profile = await apiClient.get<UserProfile>("/auth/me");
    await SecureStore.setItemAsync(USER_KEY, JSON.stringify(profile));
    return profile;
  },

  async register(payload: RegisterPayload): Promise<UserProfile> {
    await apiClient.post<UserProfile>("/auth/register", payload, AUTH_REQUEST_TIMEOUT_MS);
    try {
      return await this.login({ email: payload.email, password: payload.password });
    } catch {
      // The account exists now: do not encourage a duplicate registration retry.
      throw new ApiError(i18n.t("auth.accountCreated"), undefined, { code: "REGISTRATION_SIGN_IN_REQUIRED" });
    }
  },

  async restoreSession(): Promise<UserProfile | null> {
    const token = await SecureStore.getItemAsync(TOKEN_KEY);
    if (!token) {
      return null;
    }
    apiClient.setToken(token);
    try {
      const profile = await apiClient.get<UserProfile>("/auth/me");
      await SecureStore.setItemAsync(USER_KEY, JSON.stringify(profile));
      return profile;
    } catch (error) {
      if ((error as { status?: number }).status === 401 || (error as { code?: string }).code === "INACTIVE_USER") {
        await this.logout();
        return null;
      }
      // Offline/server failures do not revoke a locally stored session.
      const cached = await this.getCachedUser();
      if (cached) return cached;
      throw error;
    }
  },

  async logout(): Promise<void> {
    apiClient.setToken(null);
    const results = await Promise.allSettled([
      SecureStore.deleteItemAsync(TOKEN_KEY),
      SecureStore.deleteItemAsync(USER_KEY),
    ]);
    const failure = results.find((result) => result.status === "rejected");
    if (failure?.status === "rejected") throw failure.reason;
  },

  async updateProfile(payload: ProfileUpdatePayload): Promise<UserProfile> {
    const profile = await apiClient.put<UserProfile>("/auth/me", payload);
    await SecureStore.setItemAsync(USER_KEY, JSON.stringify(profile));
    return profile;
  },

  async uploadAvatar(formData: FormData): Promise<UserProfile> {
    const profile = await apiClient.postForm<UserProfile>("/auth/me/avatar", formData);
    await SecureStore.setItemAsync(USER_KEY, JSON.stringify(profile));
    return profile;
  },

  async deleteAvatar(): Promise<UserProfile> {
    const profile = await apiClient.delete<UserProfile>("/auth/me/avatar");
    await SecureStore.setItemAsync(USER_KEY, JSON.stringify(profile));
    return profile;
  },

  async changePassword(current_password: string, new_password: string): Promise<void> {
    await apiClient.put("/auth/me/password", { current_password, new_password });
  },

  async deleteAccount(): Promise<void> {
    await apiClient.delete("/auth/me");
    await this.logout();
  },

  async getCachedUser(): Promise<UserProfile | null> {
    const raw = await SecureStore.getItemAsync(USER_KEY);
    if (!raw) {
      return null;
    }
    try {
      return JSON.parse(raw) as UserProfile;
    } catch {
      return null;
    }
  },
};
