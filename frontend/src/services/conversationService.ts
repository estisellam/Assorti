import i18n from "../i18n";
import type { AdelleStructuredResponse } from "../types/stylistResponse";
import { getRequiredEnv } from "../utils/env";
import { tokenStorage } from "../utils/token";
import { http } from "./http";

export interface ConversationSummary {
  id: string;
  title: string;
  message_count: number;
  created_at: string;
  updated_at: string;
}

export interface MessageResponse {
  id: string;
  role: string;
  content: string;
  structured_payload: AdelleStructuredResponse | null;
  created_at: string;
}

export interface SendMessageResult {
  conversation_id: string;
  intent: string;
  intent_source: string;
  user_message: MessageResponse;
  assistant_message: MessageResponse;
  structured_response: AdelleStructuredResponse;
}

export interface ConversationListResult {
  items: ConversationSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ConversationDetail {
  id: string;
  title: string;
  messages: MessageResponse[];
  created_at: string;
  updated_at: string;
}

export interface SseEvent {
  kind: string;
  data: Record<string, unknown>;
}

export class StreamCancelledError extends Error {
  constructor() {
    super("Generation stopped.");
    this.name = "StreamCancelledError";
  }
}

export async function createConversation(title?: string): Promise<ConversationSummary> {
  const response = await http.post<ConversationSummary>(
    "/conversations",
    title ? { title } : {},
  );
  return response.data;
}

export async function cancelGeneration(
  conversationId: string,
  requestId?: string,
): Promise<void> {
  const query = requestId ? `?request_id=${encodeURIComponent(requestId)}` : "";
  await http.post(`/conversations/${conversationId}/chat/cancel${query}`);
}

export async function listConversations(pageSize = 20): Promise<ConversationListResult> {
  const response = await http.get<ConversationListResult>("/conversations", {
    params: { page: 1, page_size: pageSize },
  });
  return response.data;
}

export async function getConversation(conversationId: string): Promise<ConversationDetail> {
  const response = await http.get<ConversationDetail>(`/conversations/${conversationId}`);
  return response.data;
}

export async function renameConversation(
  conversationId: string,
  title: string,
): Promise<ConversationSummary> {
  const response = await http.patch<ConversationSummary>(`/conversations/${conversationId}`, {
    title,
  });
  return response.data;
}

export async function deleteConversation(conversationId: string): Promise<void> {
  await http.delete(`/conversations/${conversationId}`);
}

/** Parse complete "event: k\ndata: {...}\n\n" frames out of a growing SSE buffer. */
export function parseSseChunk(buffer: string): { events: SseEvent[]; remainder: string } {
  const events: SseEvent[] = [];
  let working = buffer;
  let splitIndex = working.indexOf("\n\n");

  while (splitIndex >= 0) {
    const frame = working.slice(0, splitIndex);
    working = working.slice(splitIndex + 2);
    const parsed = parseSseFrame(frame);
    if (parsed) {
      events.push(parsed);
    }
    splitIndex = working.indexOf("\n\n");
  }

  return { events, remainder: working };
}

/**
 * Append an SSE token without duplicating previous buffer snapshots: some
 * transports replay the cumulative assistant text on every token, others
 * send incremental deltas.
 */
export function appendStreamingToken(existing: string, token: string): string {
  if (!token) {
    return existing;
  }
  if (!existing) {
    return token;
  }
  if (token === existing || existing.endsWith(token)) {
    return existing;
  }
  if (token.startsWith(existing)) {
    return token;
  }
  if (existing.startsWith(token) && token.length < existing.length) {
    return existing;
  }
  return `${existing}${token}`;
}

function parseSseFrame(frame: string): SseEvent | null {
  let kind = "message";
  const dataLines: string[] = [];

  for (const rawLine of frame.split("\n")) {
    const line = rawLine.replace(/\r$/, "");

    if (!line || line.startsWith(":")) {
      continue;
    }

    if (line.startsWith("event:")) {
      kind = line.slice(6).trim() || "message";
      continue;
    }

    if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (!dataLines.length) {
    return null;
  }

  const payloadText = dataLines.join("\n");
  try {
    return { kind, data: JSON.parse(payloadText) as Record<string, unknown> };
  } catch {
    return { kind, data: { text: payloadText } };
  }
}

async function extractErrorMessage(response: Response): Promise<string> {
  try {
    const body = await response.json();
    return body?.error?.message || body?.detail || "Adèle could not complete this reply.";
  } catch {
    return "Adèle could not complete this reply.";
  }
}

export interface StreamMessageOptions {
  requestId: string;
  signal: AbortSignal;
}

/**
 * Stream Adèle's reply as server-sent events. Yields each event as it arrives
 * and returns the final SendMessageResult once a "done" event is parsed.
 * Throws StreamCancelledError if the server reports the generation as
 * cancelled (e.g. via a concurrent POST /chat/cancel call).
 */
export async function* streamMessage(
  conversationId: string,
  content: string,
  { requestId, signal }: StreamMessageOptions,
): AsyncGenerator<SseEvent, SendMessageResult | undefined> {
  const token = tokenStorage.get();
  const response = await fetch(
    `${getRequiredEnv("VITE_API_BASE_URL")}/conversations/${conversationId}/chat/stream`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({
        content,
        request_id: requestId,
        locale: i18n.language.toLowerCase().startsWith("he") ? "he" : "en",
      }),
      signal,
    },
  );

  if (!response.ok) {
    throw new Error(await extractErrorMessage(response));
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error("Streaming is not supported in this browser.");
  }

  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let doneResult: SendMessageResult | undefined;

  while (true) {
    const { value, done } = await reader.read();
    if (done) {
      break;
    }

    buffer += decoder.decode(value, { stream: true });
    const parsed = parseSseChunk(buffer);
    buffer = parsed.remainder;

    for (const event of parsed.events) {
      if (event.kind === "cancelled") {
        throw new StreamCancelledError();
      }
      if (event.kind === "done") {
        doneResult = event.data as unknown as SendMessageResult;
      }
      yield event;
    }
  }

  return doneResult;
}
