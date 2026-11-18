import { Platform } from "react-native";

import i18n from "../locales/i18n";
import { activeHttpLocale } from "../locales/httpLocale";

import { AI_REQUEST_TIMEOUT_MS, API_TIMEOUT_MS, getApiBaseUrl } from "./config";
import { HttpOkParseError, isHttpSuccess, parseXhrJsonBody } from "./parseXhrJson";
import { parseSseChunk, type SseEvent } from "./sse";
import { streamSseViaXhr, UserCancelledError } from "./sseXhr";
import type { SendMessageResponse } from "./types";

export { UserCancelledError } from "./sseXhr";

export type ValidationIssue = {
  field: "email" | "password" | "display_name";
  type: "missing" | "string_too_short" | "string_too_long" | "string_type" | "value_error";
};

function registrationValidationIssues(value: unknown): ValidationIssue[] {
  if (!Array.isArray(value)) return [];
  const issues: ValidationIssue[] = [];
  for (const error of value.slice(0, 20)) {
    if (!error || typeof error !== "object") continue;
    const { loc, type } = error;
    if (!Array.isArray(loc) || loc.length !== 2 || loc[0] !== "body") continue;
    if (!["email", "password", "display_name"].includes(loc[1])) continue;
    if (!["missing", "string_too_short", "string_too_long", "string_type", "value_error"].includes(type)) continue;
    // Retain only declared fields and standard categories, never rejected input,
    // validator messages/context, passwords, or arbitrary response properties.
    issues.push({ field: loc[1], type });
  }
  return issues;
}

export class ApiError extends Error {
  status?: number;
  stage?: string;
  uploadHttpOk?: boolean;
  validationIssues: readonly ValidationIssue[];
  code?: string;

  constructor(message: string, status?: number, extras?: { stage?: string; uploadHttpOk?: boolean; validationIssues?: ValidationIssue[]; code?: string }) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.stage = extras?.stage;
    this.uploadHttpOk = extras?.uploadHttpOk;
    this.validationIssues = extras?.validationIssues ?? [];
    this.code = extras?.code;
  }
}

type RequestOptions = {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  token?: string | null;
  timeoutMs?: number;
};

function shouldUseXhrStreaming(): boolean {
  return Platform.OS !== "web";
}

class ApiClient {
  private _token: string | null = null;
  private _sessionGeneration = 0;
  private _authenticationFailureGeneration: number | null = null;
  private _onAuthenticationFailure: (() => void) | null = null;

  setToken(token: string | null): void {
    this._sessionGeneration += 1;
    this._token = token;
  }

  getToken(): string | null {
    return this._token;
  }

  setOnAuthenticationFailure(handler: (() => void) | null): void {
    this._onAuthenticationFailure = handler;
  }

  get baseUrl(): string {
    return getApiBaseUrl();
  }

  async get<T>(path: string, params?: Record<string, string | undefined>): Promise<T> {
    const query = params
      ? `?${new URLSearchParams(
          Object.entries(params).filter(([, value]) => value !== undefined) as [string, string][],
        ).toString()}`
      : "";
    return this.request<T>(`${path}${query}`, { method: "GET" });
  }

  async post<T>(path: string, body?: unknown, timeoutMs?: number): Promise<T> {
    return this.request<T>(path, { method: "POST", body, timeoutMs });
  }

  async put<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>(path, { method: "PUT", body });
  }

  async patch<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>(path, { method: "PATCH", body });
  }

  async delete<T>(path: string): Promise<T> {
    return this.request<T>(path, { method: "DELETE" });
  }

  async postForm<T>(path: string, formData: FormData, timeoutMs?: number): Promise<T> {
    const requestGeneration = this._sessionGeneration;
    const requestToken = this._token;
    const url = `${this.baseUrl}${path}`;
    const waitMs = timeoutMs ?? API_TIMEOUT_MS;
    if (Platform.OS !== "web") {
      return this.postFormWithXhr<T>(url, formData, waitMs);
    }
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), waitMs);
    try {
      const headers: Record<string, string> = {
        Accept: "application/json",
        "Accept-Language": activeHttpLocale(i18n.language),
      };
      if (this._token) {
        headers.Authorization = `Bearer ${this._token}`;
      }
      const response = await fetch(url, {
        method: "POST",
        headers,
        body: formData,
        signal: controller.signal,
      });
      if (!response.ok) {
        throw await this.buildError(response, requestToken, requestGeneration);
      }
      try {
        const result = await this.parseSuccessBody<T>(response);
        this.requireCurrentSession(requestGeneration);
        return result;
      } catch (error) {
        if (error instanceof ApiError) {
          throw new ApiError(error.message, response.status, {
            stage: "response_parsed",
            uploadHttpOk: true,
          });
        }
        throw error;
      }
    } catch (error) {
      throw this.mapTransportError(error, "upload");
    } finally {
      clearTimeout(timeout);
    }
  }

  private postFormWithXhr<T>(url: string, formData: FormData, timeoutMs: number): Promise<T> {
    const requestGeneration = this._sessionGeneration;
    const requestToken = this._token;
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open("POST", url);
      xhr.setRequestHeader("Accept", "application/json");
      xhr.setRequestHeader("Accept-Language", activeHttpLocale(i18n.language));
      if (this._token) {
        xhr.setRequestHeader("Authorization", `Bearer ${this._token}`);
      }
      xhr.timeout = timeoutMs;
      xhr.onload = () => {
        if (isHttpSuccess(xhr.status)) {
          try {
            this.requireCurrentSession(requestGeneration);
            resolve(parseXhrJsonBody<T>(xhr));
          } catch (error) {
            const message =
              error instanceof HttpOkParseError ? error.message : "invalid json";
            reject(
              new ApiError("The upload completed, but the review screen could not open. Please try again.", xhr.status, {
                stage: "response_parsed",
                uploadHttpOk: true,
              }),
            );
            if (typeof __DEV__ !== "undefined" && __DEV__) {
              console.log(`[garment-upload] stage=response_parsed error=${message}`);
            }
          }
          return;
        }
        void this.buildError(
          {
            status: xhr.status,
            json: async () => {
              try {
                let text = "";
                try {
                  text = typeof xhr.responseText === "string" ? xhr.responseText : "";
                } catch {
                  text = "";
                }
                return JSON.parse(text) as { error?: { message?: string }; detail?: string };
              } catch {
                return {};
              }
            },
          } as Response,
          requestToken,
          requestGeneration,
        ).then(reject);
      };
      xhr.ontimeout = () => {
        reject(new ApiError(i18n.t("errors.timeout")));
      };
      xhr.onerror = () => {
        reject(new ApiError(i18n.t("errors.upload")));
      };
      xhr.onabort = () => {
        reject(new ApiError(i18n.t("errors.timeout")));
      };
      xhr.send(formData);
    });
  }

  private mapTransportError(error: unknown, kind: "json" | "upload"): ApiError {
    if (error instanceof ApiError) {
      return error;
    }
    if (error instanceof Error && error.name === "AbortError") {
      return new ApiError(i18n.t("errors.timeout"), undefined, { code: "TIMEOUT" });
    }
    if (kind === "upload") {
      return new ApiError(i18n.t("errors.upload"));
    }
    return new ApiError(i18n.t("errors.network"), undefined, { code: "NETWORK_ERROR" });
  }

  async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const requestGeneration = this._sessionGeneration;
    const controller = new AbortController();
    const timeout = setTimeout(
      () => controller.abort(),
      options.timeoutMs ?? API_TIMEOUT_MS,
    );
    try {
      const headers: Record<string, string> = {
        Accept: "application/json",
        "Accept-Language": activeHttpLocale(i18n.language),
      };
      if (options.body !== undefined) {
        headers["Content-Type"] = "application/json";
      }
      // Public credential endpoints must not inherit a stale restored bearer.
      const publicAuth = ["/auth/login", "/auth/register"].includes(path.split("?")[0]);
      const token = publicAuth ? null : options.token !== undefined ? options.token : this._token;
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
      const response = await fetch(`${this.baseUrl}${path}`, {
        method: options.method ?? "GET",
        headers,
        body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
        signal: controller.signal,
      });
      if (!response.ok) {
        throw await this.buildError(response, token, requestGeneration, path);
      }
      const result = await this.parseSuccessBody<T>(response);
      this.requireCurrentSession(requestGeneration);
      return result;
    } catch (error) {
      throw this.mapTransportError(error, "json");
    } finally {
      clearTimeout(timeout);
    }
  }

  async *streamSse(
    path: string,
    body: unknown,
    onEvent?: (event: SseEvent) => void,
    signal?: AbortSignal,
  ): AsyncGenerator<SseEvent, SendMessageResponse | undefined> {
    if (shouldUseXhrStreaming()) {
      return yield* this.streamSseWithXhr(path, body, onEvent, signal);
    }

    const requestGeneration = this._sessionGeneration;
    const requestToken = this._token;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), AI_REQUEST_TIMEOUT_MS);
    const onOuterAbort = () => controller.abort();
    if (signal) {
      if (signal.aborted) {
        controller.abort();
      } else {
        signal.addEventListener("abort", onOuterAbort, { once: true });
      }
    }
    try {
      const headers: Record<string, string> = {
        Accept: "text/event-stream",
        "Accept-Language": activeHttpLocale(i18n.language),
        "Content-Type": "application/json",
      };
      if (this._token) {
        headers.Authorization = `Bearer ${this._token}`;
      }
      const response = await fetch(`${this.baseUrl}${path}`, {
        method: "POST",
        headers,
        body: JSON.stringify(body),
        signal: controller.signal,
      });
      if (!response.ok) {
        throw await this.buildError(response, requestToken, requestGeneration);
      }

      this.requireCurrentSession(requestGeneration);
      const reader = response.body?.getReader?.();
      if (!reader) {
        const text = await response.text();
        let doneResponse: SendMessageResponse | undefined;
        const parsed = parseSseChunk(`${text}\n\n`);
        for (const event of parsed.events) {
          this.requireCurrentSession(requestGeneration);
          onEvent?.(event);
          yield event;
          if (event.kind === "done") {
            doneResponse = event.data as unknown as SendMessageResponse;
          }
        }
        this.requireCurrentSession(requestGeneration);
        return doneResponse;
      }

      const decoder = new TextDecoder("utf-8");
      let buffer = "";
      let doneResponse: SendMessageResponse | undefined;

      while (true) {
        const { value, done } = await reader.read();
        if (done) {
          break;
        }
        buffer += decoder.decode(value, { stream: true });
        const parsed = parseSseChunk(buffer);
        buffer = parsed.remainder;
        for (const event of parsed.events) {
          this.requireCurrentSession(requestGeneration);
          onEvent?.(event);
          yield event;
          if (event.kind === "done") {
            doneResponse = event.data as unknown as SendMessageResponse;
          }
        }
      }

      if (buffer.trim()) {
        const parsed = parseSseChunk(`${buffer}\n\n`);
        for (const event of parsed.events) {
          this.requireCurrentSession(requestGeneration);
          onEvent?.(event);
          yield event;
          if (event.kind === "done") {
            doneResponse = event.data as unknown as SendMessageResponse;
          }
        }
      }

      this.requireCurrentSession(requestGeneration);
      return doneResponse;
    } catch (error) {
      if (error instanceof ApiError) {
        throw error;
      }
      if (error instanceof Error && error.name === "AbortError") {
        if (signal?.aborted) {
          throw new UserCancelledError();
        }
        throw new ApiError(i18n.t("errors.timeout"));
      }
      throw new ApiError(i18n.t("errors.network"));
    } finally {
      clearTimeout(timeout);
    }
  }

  private async *streamSseWithXhr(
    path: string,
    body: unknown,
    onEvent?: (event: SseEvent) => void,
    signal?: AbortSignal,
  ): AsyncGenerator<SseEvent, SendMessageResponse | undefined> {
    const requestGeneration = this._sessionGeneration;
    const queue: SseEvent[] = [];
    let notify: (() => void) | null = null;
    let finished = false;
    let doneResponse: SendMessageResponse | undefined;
    let failure: Error | undefined;

    const waitForEvent = () =>
      new Promise<void>((resolve) => {
        notify = resolve;
      });

    const pushEvent = (event: SseEvent) => {
      if (requestGeneration !== this._sessionGeneration) return;
      queue.push(event);
      onEvent?.(event);
      notify?.();
      notify = null;
    };

    const xhrPromise = streamSseViaXhr({
      url: `${this.baseUrl}${path}`,
      body,
      token: this._token,
      timeoutMs: AI_REQUEST_TIMEOUT_MS,
      onEvent: pushEvent,
      signal,
    })
      .then((response) => {
        doneResponse = response;
      })
      .catch((error: unknown) => {
        failure = error instanceof Error ? error : new Error("Stream failed");
      })
      .finally(() => {
        finished = true;
        notify?.();
        notify = null;
      });

    while (!finished || queue.length > 0) {
      while (queue.length > 0) {
        const event = queue.shift();
        if (event) {
          this.requireCurrentSession(requestGeneration);
          if (event.kind === "done") {
            doneResponse = event.data as unknown as SendMessageResponse;
          }
          yield event;
        }
      }
      if (!finished) {
        await waitForEvent();
      }
    }

    await xhrPromise;
    this.requireCurrentSession(requestGeneration);

    if (failure) {
      if (failure.name === "UserCancelledError") {
        throw failure;
      }
      if (failure.message === "Stream aborted") {
        throw new ApiError(i18n.t("errors.timeout"));
      }
      throw new ApiError(i18n.t("errors.network"));
    }

    this.requireCurrentSession(requestGeneration);
    return doneResponse;
  }

  private async parseSuccessBody<T>(response: Response): Promise<T> {
    if (response.status === 204 || response.status === 205) {
      return undefined as T;
    }
    const text = await response.text();
    if (!text.trim()) {
      return undefined as T;
    }
    try {
      return JSON.parse(text) as T;
    } catch {
      throw new ApiError(i18n.t("errors.generic"), response.status);
    }
  }

  private requireCurrentSession(generation: number): void {
    if (generation !== this._sessionGeneration) throw new ApiError(i18n.t("errors.auth"));
  }

  private notifyAuthenticationFailure(requestToken: string | null, generation: number): void {
    if (generation === this._sessionGeneration && requestToken && requestToken === this._token && this._authenticationFailureGeneration !== generation) {
      this._authenticationFailureGeneration = generation;
      this._onAuthenticationFailure?.();
    }
  }

  private async buildError(response: Response, requestToken: string | null = null, generation = this._sessionGeneration, path = ""): Promise<ApiError> {
    let validationIssues: ValidationIssue[] = [];
    let code: string | undefined;
    try {
      const payload = await response.json();
      const allowedCodes = ["INVALID_CREDENTIALS", "INVALID_TOKEN", "INACTIVE_USER", "EMAIL_ALREADY_REGISTERED", "VALIDATION_ERROR", "DATABASE_UNAVAILABLE", "INTERNAL_SERVER_ERROR", "INCORRECT_PASSWORD"];
      if (allowedCodes.includes(payload?.error?.code)) code = payload.error.code;
      validationIssues = registrationValidationIssues(payload?.error?.details?.errors ?? payload?.detail);
    } catch {
      // Never surface response text, validation input or exception details.
    }
    const credentialRequest = path.split("?")[0] === "/auth/login";
    if (response.status === 401 && code === "INCORRECT_PASSWORD" && path.split("?")[0] === "/auth/me/password") {
      return new ApiError(i18n.t("auth.currentPasswordIncorrect"), 401, { code });
    }
    if (response.status === 401) {
      if (credentialRequest) {
        return new ApiError(i18n.t("auth.incorrectCredentials"), 401, { code: "INVALID_CREDENTIALS" });
      }
      this.notifyAuthenticationFailure(requestToken, generation);
      return new ApiError(i18n.t("errors.auth"), 401, { code: "INVALID_TOKEN" });
    }
    if (response.status === 403) {
      if (code === "INACTIVE_USER") this.notifyAuthenticationFailure(requestToken, generation);
      const key = code === "INACTIVE_USER" ? "auth.accountUnavailable" : "errors.forbidden";
      return new ApiError(i18n.t(key), response.status, { code: code ?? "FORBIDDEN" });
    }
    if (response.status === 409 && code === "EMAIL_ALREADY_REGISTERED") {
      return new ApiError(i18n.t("auth.registrationConflict"), response.status, { code });
    }
    if (response.status === 422) {
      return new ApiError(i18n.t("errors.validation"), response.status, { code: "VALIDATION_ERROR", validationIssues });
    }
    if (response.status === 408 || response.status === 504) {
      return new ApiError(i18n.t("errors.timeout"), response.status, { code: "TIMEOUT" });
    }
    if (response.status >= 500) {
      return new ApiError(i18n.t("errors.unavailable"), response.status, { code: "SERVER_UNAVAILABLE" });
    }
    const keys: Record<number, string> = { 403: "errors.forbidden", 404: "errors.notFound", 409: "errors.conflict", 429: "errors.rateLimited" };
    const codes: Record<number, string> = { 404: "NOT_FOUND", 409: "CONFLICT", 429: "RATE_LIMITED" };
    return new ApiError(i18n.t(keys[response.status] ?? "errors.generic"), response.status, { code: code ?? codes[response.status] ?? "REQUEST_FAILED" });
  }
}

export const apiClient = new ApiClient();
