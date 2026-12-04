import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { useStylist } from "./useStylist";
import {
  cancelGeneration,
  createConversation,
  deleteConversation,
  getConversation,
  listConversations,
  renameConversation,
  streamMessage,
  StreamCancelledError,
  type SendMessageResult,
  type SseEvent,
} from "../services/conversationService";
import { getProfileSnapshot } from "../services/profileService";

vi.mock("../services/conversationService", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../services/conversationService")>();
  return {
    ...actual,
    createConversation: vi.fn(),
    cancelGeneration: vi.fn(),
    streamMessage: vi.fn(),
    listConversations: vi.fn(),
    getConversation: vi.fn(),
    renameConversation: vi.fn(),
    deleteConversation: vi.fn(),
  };
});
vi.mock("../services/profileService", () => ({ getProfileSnapshot: vi.fn() }));

const emptySnapshot = { categories: [], clothingItems: [], outfits: [], user: {} as never };
const emptyConversationList = { items: [], total: 0, page: 1, page_size: 20, total_pages: 0 };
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
    vi.mocked(listConversations).mockResolvedValue(emptyConversationList);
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

  it("attaches the backend's generated outfit card to the finalized assistant message", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue(emptyConversationList);
    vi.mocked(createConversation).mockResolvedValue(backendSummary);
    const doneResult: SendMessageResult = {
      conversation_id: "backend-1",
      intent: "outfit_recommendation",
      intent_source: "model",
      user_message: { id: "u1", role: "user", content: "What should I wear?", structured_payload: null, created_at: "now" },
      assistant_message: { id: "a1", role: "assistant", content: "Here's a look.", structured_payload: null, created_at: "now" },
      structured_response: {
        generated_outfit: { item_ids: ["item-1"], name: "Brunch look" },
      },
    };
    async function* fakeStream(): AsyncGenerator<SseEvent, SendMessageResult | undefined> {
      yield { kind: "token", data: { text: "Here's a look." } };
      return doneResult;
    }
    vi.mocked(streamMessage).mockReturnValue(fakeStream());

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);

    await act(async () => {
      await result.current.sendMessage("What should I wear?");
    });

    expect(result.current.activeConversation.messages.at(-1)?.outfit?.name).toBe("Brunch look");
  });

  it("sends the vacation photo before the note when the connection fails", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue(emptyConversationList);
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

    const assistants = result.current.activeConversation.messages.filter(
      (message) => message.role === "assistant" && message.id !== "assistant-intro",
    );
    expect(result.current.error).toBeNull();
    expect(assistants[0]?.imageSrc).toBe("/brand/adele-vacation.jpg");
    expect(assistants[0]?.content).toBe("");
    expect(assistants[1]?.content).toMatch(/gone on vacation/i);
    expect(assistants[1]?.link?.label).toMatch(/employer/i);
    expect(assistants.some((message) => message.role === "assistant" && message.content === "" && !message.imageSrc)).toBe(false);
  });

  it("keeps a plain error when the failure is not a connection problem", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue(emptyConversationList);
    vi.mocked(createConversation).mockResolvedValue(backendSummary);
    async function* failingStream(): AsyncGenerator<SseEvent, SendMessageResult | undefined> {
      throw new Error("Adèle could not complete this reply.");
    }
    vi.mocked(streamMessage).mockReturnValue(failingStream());

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);

    await act(async () => {
      await result.current.sendMessage("מה ללבוש למסיבה?");
    });

    expect(result.current.error).toBe("Adèle could not complete this reply.");
    expect(result.current.activeConversation.messages.some((message) => message.imageSrc)).toBe(false);
  });

  it("writes the vacation note in Hebrew when the user wrote in Hebrew", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue(emptyConversationList);
    vi.mocked(createConversation).mockResolvedValue(backendSummary);
    async function* failingStream(): AsyncGenerator<SseEvent, SendMessageResult | undefined> {
      throw new Error("Failed to fetch");
    }
    vi.mocked(streamMessage).mockReturnValue(failingStream());

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);

    await act(async () => {
      await result.current.sendMessage("מה ללבוש למסיבה?");
    });

    const assistants = result.current.activeConversation.messages.filter(
      (message) => message.role === "assistant" && message.id !== "assistant-intro",
    );
    expect(assistants[0]?.imageAlt).toMatch(/חופשה/);
    expect(assistants[1]?.content).toMatch(/יצאתי לחופשה/);
    expect(assistants[1]?.content).toMatch(/מעסיק/);
    expect(assistants[0]?.imageSrc).toBe("/brand/adele-vacation.jpg");
    expect(assistants.findIndex((message) => message.imageSrc)).toBeLessThan(
      assistants.findIndex((message) => message.content.includes("יצאתי לחופשה")),
    );
  });

  it("stops generation on demand: aborts locally and asks the server to cancel without showing an error", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue(emptyConversationList);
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

describe("useStylist persisted conversation history", () => {
  const summaryA = {
    id: "backend-a",
    title: "Weekend brunch look",
    message_count: 2,
    created_at: "now",
    updated_at: "2026-11-20T00:00:00Z",
  };
  const summaryB = {
    id: "backend-b",
    title: "Interview outfit",
    message_count: 2,
    created_at: "now",
    updated_at: "2026-11-10T00:00:00Z",
  };
  const detailFor = (summary: typeof summaryA) => ({
    id: summary.id,
    title: summary.title,
    created_at: summary.created_at,
    updated_at: summary.updated_at,
    messages: [
      { id: `${summary.id}-u1`, role: "user", content: "Hello", structured_payload: null, created_at: "now" },
      { id: `${summary.id}-a1`, role: "assistant", content: "Hi!", structured_payload: null, created_at: "now" },
    ],
  });

  it("loads the persisted conversation list on mount and opens the most recently updated one", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue({
      items: [summaryA, summaryB],
      total: 2,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.mocked(getConversation).mockResolvedValue(detailFor(summaryA));

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);

    await waitFor(() => expect(result.current.conversations).toHaveLength(2));
    await waitFor(() => expect(result.current.activeConversation.id).toBe(summaryA.id));
    expect(result.current.activeConversation.messages.map((message) => message.content)).toEqual([
      "Hello",
      "Hi!",
    ]);
  });

  it("re-extracts a generated outfit card from a reloaded assistant message's structured payload", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue({
      items: [summaryA],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.mocked(getConversation).mockResolvedValue({
      ...detailFor(summaryA),
      messages: [
        { id: `${summaryA.id}-u1`, role: "user", content: "What should I wear?", structured_payload: null, created_at: "now" },
        {
          id: `${summaryA.id}-a1`,
          role: "assistant",
          content: "Here's a look.",
          structured_payload: { generated_outfit: { item_ids: ["item-1"], name: "Interview look" } },
          created_at: "now",
        },
      ],
    });

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);

    await waitFor(() => expect(result.current.activeConversation.id).toBe(summaryA.id));
    expect(result.current.activeConversation.messages.at(-1)?.outfit?.name).toBe("Interview look");
  });

  it("lazily fetches messages the first time a conversation is opened, and not again on a second open", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue({
      items: [summaryA, summaryB],
      total: 2,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.mocked(getConversation).mockImplementation(async (id: string) =>
      id === summaryA.id ? detailFor(summaryA) : detailFor(summaryB),
    );

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);
    await waitFor(() => expect(result.current.activeConversation.id).toBe(summaryA.id));

    act(() => {
      result.current.openConversation(summaryB.id);
    });
    await waitFor(() =>
      expect(result.current.conversations.find((c) => c.id === summaryB.id)?.messages).toHaveLength(2),
    );
    expect(getConversation).toHaveBeenCalledTimes(2);

    act(() => {
      result.current.openConversation(summaryB.id);
    });
    expect(getConversation).toHaveBeenCalledTimes(2);
  });

  it("renames a persisted conversation on the backend", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue({
      items: [summaryA],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.mocked(getConversation).mockResolvedValue(detailFor(summaryA));
    vi.mocked(renameConversation).mockResolvedValue({ ...summaryA, title: "Renamed" });

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);
    await waitFor(() => expect(result.current.activeConversation.id).toBe(summaryA.id));

    act(() => {
      result.current.renameConversation(summaryA.id, "Renamed");
    });

    expect(renameConversation).toHaveBeenCalledWith(summaryA.id, "Renamed");
    expect(result.current.activeConversation.title).toBe("Renamed");
  });

  it("reverts the title and surfaces an error when the rename request fails", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue({
      items: [summaryA],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.mocked(getConversation).mockResolvedValue(detailFor(summaryA));
    vi.mocked(renameConversation).mockRejectedValue(new Error("Rename failed."));

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);
    await waitFor(() => expect(result.current.activeConversation.id).toBe(summaryA.id));

    await act(async () => {
      result.current.renameConversation(summaryA.id, "Renamed");
      await Promise.resolve();
      await Promise.resolve();
    });

    await waitFor(() => expect(result.current.activeConversation.title).toBe(summaryA.title));
    expect(result.current.error).toBe("Rename failed.");
  });

  it("deletes a persisted conversation on the backend, keeping it locally if the request fails", async () => {
    vi.mocked(getProfileSnapshot).mockResolvedValue(emptySnapshot);
    vi.mocked(listConversations).mockResolvedValue({
      items: [summaryA, summaryB],
      total: 2,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.mocked(getConversation).mockResolvedValue(detailFor(summaryA));
    vi.mocked(deleteConversation).mockRejectedValueOnce(new Error("Delete failed."));
    vi.mocked(deleteConversation).mockResolvedValueOnce(undefined);

    const { result } = renderHook(() => useStylist());
    await waitForWardrobeLoad(result);
    await waitFor(() => expect(result.current.conversations).toHaveLength(2));

    await act(async () => {
      result.current.deleteConversation(summaryB.id);
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.error).toBe("Delete failed.");
    expect(result.current.conversations.some((c) => c.id === summaryB.id)).toBe(true);

    await act(async () => {
      result.current.deleteConversation(summaryB.id);
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(result.current.conversations.some((c) => c.id === summaryB.id)).toBe(false);
  });
});
