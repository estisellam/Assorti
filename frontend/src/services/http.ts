import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

import type { ApiErrorPayload } from "../types/api";
import { getRequiredEnv } from "../utils/env";
import { isTokenExpired, tokenStorage } from "../utils/token";

type UnauthorizedHandler = () => void;

let unauthorizedHandler: UnauthorizedHandler | null = null;

export const http = axios.create({
  baseURL: getRequiredEnv("VITE_API_BASE_URL"),
  headers: {
    "Content-Type": "application/json",
  },
});

http.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenStorage.get();

  if (token && isTokenExpired(token)) {
    tokenStorage.clear();
    unauthorizedHandler?.();
    return config;
  }

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }

  return config;
});

http.interceptors.response.use(
  (response) => response,
  (error: AxiosError<ApiErrorPayload>) => {
    if (error.response?.status === 401) {
      tokenStorage.clear();
      unauthorizedHandler?.();
    }

    return Promise.reject(error);
  },
);

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler;
}

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError<ApiErrorPayload>(error)) {
    return (
      error.response?.data.error?.message ||
      (typeof error.response?.data.detail === "string" ? error.response.data.detail : undefined) ||
      error.message ||
      "Something went wrong. Please try again."
    );
  }

  if (error instanceof Error) {
    return error.message;
  }

  return "Something went wrong. Please try again.";
}
