import Constants from "expo-constants";
import { Platform } from "react-native";

import { validateApiBaseUrl } from "./apiUrlPolicy";

const DEFAULT_IOS_BASE = "http://127.0.0.1:8000/api/v1";
const DEFAULT_ANDROID_BASE = "http://10.0.2.2:8000/api/v1";

function isDevelopmentRuntime(): boolean {
  return typeof __DEV__ !== "undefined" && __DEV__;
}

function configuredApiUrl(): string {
  const fromEnv = process.env.EXPO_PUBLIC_API_URL?.trim();
  if (fromEnv) {
    return fromEnv.replace(/\/$/, "");
  }
  const fromExtra = Constants.expoConfig?.extra?.apiUrl;
  if (typeof fromExtra === "string" && fromExtra.trim()) {
    return fromExtra.trim().replace(/\/$/, "");
  }
  return "";
}

export function getApiBaseUrl(): string {
  const configured = configuredApiUrl();
  const isDev = isDevelopmentRuntime();
  if (isDev) {
    if (configured) {
      return validateApiBaseUrl(configured, true);
    }
    if (Platform.OS === "android") {
      return DEFAULT_ANDROID_BASE;
    }
    return DEFAULT_IOS_BASE;
  }
  if (!configured) {
    throw new Error(
      "Assorti is missing a production API URL. Set EXPO_PUBLIC_API_URL or extra.apiUrl before a store build. Do not ship localhost.",
    );
  }
  return validateApiBaseUrl(configured, false);
}

export function resolveMediaUrl(path: string | null | undefined, baseUrl: string): string | null {
  if (!path) {
    return null;
  }
  const trimmed = path.trim();
  if (!trimmed) {
    return null;
  }
  if (/^https?:\/\//i.test(trimmed)) {
    return trimmed;
  }
  const origin = baseUrl.replace(/\/api\/v1\/?$/i, "").replace(/\/$/, "");
  return `${origin}/${trimmed.replace(/^\//, "")}`;
}

export const API_TIMEOUT_MS = 30_000;
/** Match backend Ollama generation budget (360s) for local Vision. */
export const AI_REQUEST_TIMEOUT_MS = 360_000;
export const AUTH_REQUEST_TIMEOUT_MS = 90_000;
