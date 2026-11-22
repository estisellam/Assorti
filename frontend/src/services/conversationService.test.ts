import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  appendStreamingToken,
  parseSseChunk,
  StreamCancelledError,
  streamMessage,
} from "./conversationService";

function fakeResponse(frames: string[], ok = true, status = 200) {
  let index = 0;
  const encoder = new TextEncoder();
  return {
    ok,
    status,
    json: async () => ({ error: { message: "Adèle is unavailable." } }),
    body: {
      getReader: () => ({
        read: async () => {
          if (index >= frames.length) {
            return { value: undefined, done: true };
          }
          const value = encoder.encode(frames[index]);
          index += 1;
          return { value, done: false };
        },
      }),
    },
  };
}

describe("parseSseChunk", () => {
  it("parses complete frames and keeps a trailing partial frame as remainder", () => {
    const { events, remainder } = parseSseChunk(
      'event: token\ndata: {"text":"Hi","request_id":"r1"}\n\nevent: do',
    );

    expect(events).toEqual([{ kind: "token", data: { text: "Hi", request_id: "r1" } }]);
    expect(remainder).toBe("event: do");
  });
});

describe("appendStreamingToken", () => {
  it("handles both cumulative and incremental token transports without duplication", () => {
    expect(appendStreamingToken("", "Hello")).toBe("Hello");
    expect(appendStreamingToken("Hello", "Hello there")).toBe("Hello there");
    expect(appendStreamingToken("Hello there", " friend")).toBe("Hello there friend");
    expect(appendStreamingToken("Hello", "Hello")).toBe("Hello");
  });
});

describe("streamMessage", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("yields token events and returns the final result on a done event", async () => {
    const doneResult = {
      conversation_id: "c1",
      intent: "chat",
      intent_source: "model",
      user_message: { id: "u1", role: "user", content: "hi", structured_payload: null, created_at: "now" },
      assistant_message: { id: "a1", role: "assistant", content: "Hello!", structured_payload: null, created_at: "now" },
      structured_response: {},
    };
    vi.mocked(fetch).mockResolvedValueOnce(
      fakeResponse([
        'event: token\ndata: {"text":"Hel","request_id":"r1"}\n\n',
        'event: token\ndata: {"text":"Hello!","request_id":"r1"}\n\n',
        `event: done\ndata: ${JSON.stringify({ ...doneResult, request_id: "r1" })}\n\n`,
      ]) as unknown as Response,
    );

    const generator = streamMessage("conv-1", "hi", {
      requestId: "r1",
      signal: new AbortController().signal,
    });

    const events = [];
    let result = await generator.next();
    while (!result.done) {
      events.push(result.value);
      result = await generator.next();
    }

    expect(events.map((event) => event.kind)).toEqual(["token", "token", "done"]);
    expect(result.value?.assistant_message.content).toBe("Hello!");
  });

  it("throws StreamCancelledError when the server emits a cancelled event", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      fakeResponse(['event: cancelled\ndata: {"stage":"cancelled","request_id":"r1"}\n\n']) as unknown as Response,
    );

    const generator = streamMessage("conv-1", "hi", {
      requestId: "r1",
      signal: new AbortController().signal,
    });

    await expect(generator.next()).rejects.toBeInstanceOf(StreamCancelledError);
  });

  it("throws a friendly error when the server responds with a non-OK status", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(fakeResponse([], false, 500) as unknown as Response);

    const generator = streamMessage("conv-1", "hi", {
      requestId: "r1",
      signal: new AbortController().signal,
    });

    await expect(generator.next()).rejects.toThrow("Adèle is unavailable.");
  });
});
