import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useStylist } from "./useStylist";
import {
  cancelGeneration,
  createConversation,
  streamMessage,
  StreamCancelledError,
  type SendMessageResult,
  type SseEvent,
} from "../services/conversationService";
import { getProfileSnapshot } from "../services/profileService";

vi.mock("../services/conversationService", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../services/conversationService")>();
  return { ...actual, createConversation: vi.fn(), cancelGeneration: vi.fn(), streamMessage: vi.fn() };
});
vi.mock("../services/profileService", () => ({ getProfileSnapshot: vi.fn() }));

const emptySnapshot = { categories: [], clothingItems: [], outfits: [], user: {} as never };
const backendSummary = {
  id: "backend-1",
  title: "New styling session",
  message_count: 0,
  created_at: "now",
  updated_at: "now",
};

afterEach(() => {
  vi.restoreAllMocks();
  vi.clearAllMocks();
});

async function waitForWardrobeLoad(result: { current: ReturnType<typeof useStylist> }) {
  await waitFor(() => expect(result.current.isLoading).toBe(false));
}

describe("useStylist real backend streaming", () => {
  it("lazily creates the backend conversation, streams tokens, and finalizes with the server's message", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(createConversation).mockResolvedValue(backendSummary);
    const doneResult: SendMessageResult = {
      conversation_id: "backend-1",
      intent: "chat",
      intent_source: "model",
      user_message: { id: "u1", role: "user", content: "Hi there", structured_payload: null, created_at: "now" },
      assistant_message: { id: "a1", role: "assistant", content: "Hello!", structured_payload: null, created_at: "now" },
      structured_response: {},
    };
    async function* fakeStream(): AsyncGenerator<SseEvent, SendMessageResult | undefined> {
      yield { kind: "token", data: { text: "Hel" } };
      yield { kind: "token", data: { text: "Hello!" } };
      return doneResult;
    }
    vi.mocked(streamMessage).mockReturnValue(fakeStream());

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);

    await act(async () => {
      await result.current.sendMessage("Hi there");
    });

    expect(createConversation).toHaveBeenCalledWith("New styling session");
    expect(result.current.activeConversation.backendId).toBe("backend-1");
    expect(result.current.activeConversation.messages.at(-1)?.content).toBe("Hello!");
    expect(result.current.isTyping).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("drops the empty placeholder and surfaces a friendly error when streaming fails with no tokens", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(createConversation).mockResolvedValue(backendSummary);
    async function* failingStream(): AsyncGenerator<SseEvent, SendMessageResult | undefined> {
      throw new Error("Network down.");
    }
    vi.mocked(streamMessage).mockReturnValue(failingStream());

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);

    await act(async () => {
      await result.current.sendMessage("Hi there");
    });

    expect(result.current.error).toBe("Network down.");
    expect(result.current.activeConversation.messages.some((message) => message.role === "assistant" && message.content === "")).toBe(false);
  });

  it("stops generation on demand: aborts locally and asks the server to cancel without showing an error", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(createConversation).mockResolvedValue(backendSummary);
    vi.mocked(cancelGeneration).mockResolvedValue(undefined);
    let rejectStream: (error: unknown) => void = () => {};
    async function* controllableStream(): AsyncGenerator<SseEvent, SendMessageResult | undefined> {
      yield { kind: "token", data: { text: "Hel" } };
      await new Promise((_, reject) => {
        rejectStream = reject;
      });
      return undefined;
    }
    vi.mocked(streamMessage).mockReturnValue(controllableStream());

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);

    let sendPromise!: Promise<void>;
    await act(async () => {
      sendPromise = result.current.sendMessage("Hi there");
      await Promise.resolve();
      await Promise.resolve();
    });

    act(() => {
      result.current.stopGenerating();
    });

    await act(async () => {
      rejectStream(new StreamCancelledError());
      await sendPromise;
    });

    expect(cancelGeneration).toHaveBeenCalledWith("backend-1", expect.any(String));
    expect(result.current.error).toBeNull();
    expect(result.current.activeConversation.messages.some((message) => message.content === "Hel")).toBe(false);
  });
});
