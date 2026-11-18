import type { SendMessageResponse } from "./types";
import { parseSseChunk, type SseEvent } from "./sse";
import i18n from "../locales/i18n";
import { activeHttpLocale } from "../locales/httpLocale";

export class UserCancelledError extends Error {
  constructor() {
    super("cancelled");
    this.name = "UserCancelledError";
  }
}

type StreamSseXhrOptions = {
  url: string;
  body: unknown;
  token: string | null;
  timeoutMs: number;
  onEvent?: (event: SseEvent) => void;
  signal?: AbortSignal;
};

export function streamSseViaXhr({
  url,
  body,
  token,
  timeoutMs,
  onEvent,
  signal,
}: StreamSseXhrOptions): Promise<SendMessageResponse | undefined> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    let sseBuffer = "";
    let lastIndex = 0;
    let doneResponse: SendMessageResponse | undefined;
    let userAborted = false;

    const flushEvents = (events: SseEvent[]) => {
      for (const event of events) {
        onEvent?.(event);
        if (event.kind === "done") {
          doneResponse = event.data as unknown as SendMessageResponse;
        }
      }
    };

    const processNewText = (chunk: string) => {
      if (!chunk) {
        return;
      }
      sseBuffer += chunk;
      const parsed = parseSseChunk(sseBuffer);
      sseBuffer = parsed.remainder;
      flushEvents(parsed.events);
    };

    const timeout = setTimeout(() => {
      xhr.abort();
    }, timeoutMs);

    const onUserAbort = () => {
      userAborted = true;
      xhr.abort();
    };
    if (signal) {
      if (signal.aborted) {
        onUserAbort();
      } else {
        signal.addEventListener("abort", onUserAbort, { once: true });
      }
    }

    xhr.open("POST", url);
    xhr.setRequestHeader("Content-Type", "application/json");
    xhr.setRequestHeader("Accept", "text/event-stream");
    xhr.setRequestHeader("Accept-Language", activeHttpLocale(i18n.language));
    if (token) {
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    }

    xhr.onprogress = () => {
      const chunk = xhr.responseText.slice(lastIndex);
      lastIndex = xhr.responseText.length;
      processNewText(chunk);
    };

    xhr.onload = () => {
      clearTimeout(timeout);
      const tail = xhr.responseText.slice(lastIndex);
      lastIndex = xhr.responseText.length;
      processNewText(tail);
      if (sseBuffer.trim()) {
        const parsed = parseSseChunk(`${sseBuffer}\n\n`);
        flushEvents(parsed.events);
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(doneResponse);
        return;
      }
      if (doneResponse) {
        resolve(doneResponse);
        return;
      }
      reject(new Error(`Stream failed with status ${xhr.status}`));
    };

    xhr.onerror = () => {
      clearTimeout(timeout);
      reject(new Error("Stream network error"));
    };

    xhr.onabort = () => {
      clearTimeout(timeout);
      if (doneResponse) {
        resolve(doneResponse);
        return;
      }
      if (userAborted) {
        reject(new UserCancelledError());
        return;
      }
      reject(new Error("Stream aborted"));
    };

    xhr.send(JSON.stringify(body));
  });
}
