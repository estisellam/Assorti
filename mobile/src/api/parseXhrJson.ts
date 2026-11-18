/** Read JSON from XMLHttpRequest without assuming responseType === "text". */

export type XhrLike = {
  status: number;
  responseType?: string;
  responseText?: string | null;
  response?: unknown;
};

export class HttpOkParseError extends Error {
  readonly httpStatus: number;

  constructor(httpStatus: number, message: string) {
    super(message);
    this.name = "HttpOkParseError";
    this.httpStatus = httpStatus;
  }
}

export function isHttpSuccess(status: number): boolean {
  return status >= 200 && status < 300;
}

export function parseXhrJsonBody<T>(xhr: XhrLike): T {
  if (xhr.status === 204 || xhr.status === 205) {
    return undefined as T;
  }
  const response = xhr.response;
  if (response != null && typeof response === "object" && !ArrayBuffer.isView(response)) {
    return response as T;
  }
  let text = "";
  try {
    if (typeof xhr.responseText === "string") {
      text = xhr.responseText;
    }
  } catch {
    text = "";
  }
  if (!text.trim() && typeof response === "string") {
    text = response;
  }
  if (!text.trim()) {
    if (isHttpSuccess(xhr.status)) {
      throw new HttpOkParseError(xhr.status, "empty upload response body");
    }
    return undefined as T;
  }
  try {
    return JSON.parse(text) as T;
  } catch (error) {
    const reason = error instanceof Error ? error.message : "invalid json";
    throw new HttpOkParseError(xhr.status, reason);
  }
}
