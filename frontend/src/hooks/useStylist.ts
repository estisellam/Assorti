import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  appendStreamingToken,
  cancelGeneration,
  createConversation,
  streamMessage,
  StreamCancelledError,
} from "../services/conversationService";
import { getApiErrorMessage } from "../services/http";
import { getProfileSnapshot } from "../services/profileService";
import type { Category } from "../types/category";
import type { ClothingItem } from "../types/clothingItem";
import type { StylistConversation, StylistMessage } from "../types/stylist";

interface WardrobeSummaryData {
  categories: Category[];
  clothingItems: ClothingItem[];
}

interface UseStylistState {
  activeConversation: StylistConversation;
  conversations: StylistConversation[];
  error: string | null;
  isLoading: boolean;
  isTyping: boolean;
  wardrobe: WardrobeSummaryData;
  deleteConversation: (conversationId: string) => void;
  openConversation: (conversationId: string) => void;
  renameConversation: (conversationId: string, title: string) => void;
  sendMessage: (content: string) => Promise<void>;
  startNewConversation: () => void;
  stopGenerating: () => void;
}

const assistantIntro: StylistMessage = {
  id: "assistant-intro",
  content:
    "Tell me where you are going, how you want to feel, and any pieces you want to wear. I will shape the look around your wardrobe.",
  createdAt: new Date().toISOString(),
  role: "assistant",
};

function createLocalConversation(title = "New styling session"): StylistConversation {
  const now = new Date().toISOString();

  return {
    id: `conversation-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    backendId: null,
    messages: [assistantIntro],
    recommendations: [],
    title,
    updatedAt: now,
  };
}

function createLocalMessage(role: StylistMessage["role"], content: string): StylistMessage {
  return {
    id: `${role}-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    content,
    createdAt: new Date().toISOString(),
    role,
  };
}

function getConversationTitle(content: string): string {
  const trimmed = content.trim();
  return trimmed.length > 34 ? `${trimmed.slice(0, 34)}...` : trimmed;
}

export function useStylist(): UseStylistState {
  const [wardrobe, setWardrobe] = useState<WardrobeSummaryData>({
    categories: [],
    clothingItems: [],
  });
  const [conversations, setConversations] = useState<StylistConversation[]>(() => [
    createLocalConversation(),
  ]);
  const [activeConversationId, setActiveConversationId] = useState(
    () => conversations[0].id,
  );
  const [isLoading, setIsLoading] = useState(true);
  const [isTyping, setIsTyping] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const abortControllerRef = useRef<AbortController | null>(null);
  const activeRequestRef = useRef<{ conversationId: string; backendId: string; requestId: string } | null>(
    null,
  );

  useEffect(() => {
    let isMounted = true;

    async function loadWardrobe(): Promise<void> {
      setIsLoading(true);
      setError(null);

      try {
        const snapshot = await getProfileSnapshot();

        if (!isMounted) {
          return;
        }

        setWardrobe({
          categories: snapshot.categories,
          clothingItems: snapshot.clothingItems,
        });
      } catch (loadError) {
        if (isMounted) {
          setError(getApiErrorMessage(loadError));
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    void loadWardrobe();

    return () => {
      isMounted = false;
    };
  }, []);

  const activeConversation = useMemo(
    () =>
      conversations.find((conversation) => conversation.id === activeConversationId) ??
      conversations[0],
    [activeConversationId, conversations],
  );

  const updateConversation = useCallback(
    (
      conversationId: string,
      updater: (conversation: StylistConversation) => StylistConversation,
    ): void => {
      setConversations((current) =>
        current.map((conversation) =>
          conversation.id === conversationId ? updater(conversation) : conversation,
        ),
      );
    },
    [],
  );

  const sendMessage = useCallback(
    async (content: string): Promise<void> => {
      const trimmed = content.trim();

      if (!trimmed || isTyping) {
        return;
      }

      const conversationId = activeConversation.id;
      const userMessage = createLocalMessage("user", trimmed);
      const assistantMessage = createLocalMessage("assistant", "");
      const isFirstUserMessage =
        activeConversation.messages.filter((message) => message.role === "user")
          .length === 0;

      updateConversation(conversationId, (conversation) => ({
        ...conversation,
        messages: [...conversation.messages, userMessage, assistantMessage],
        title: isFirstUserMessage
          ? getConversationTitle(trimmed)
          : conversation.title,
        updatedAt: userMessage.createdAt,
      }));

      setIsTyping(true);
      setError(null);

      const controller = new AbortController();
      abortControllerRef.current = controller;
      const requestId = `web-${Date.now()}-${Math.random().toString(16).slice(2)}`;

      let assistantContent = "";

      try {
        let backendId = activeConversation.backendId;
        if (!backendId) {
          const created = await createConversation(activeConversation.title);
          backendId = created.id;
          updateConversation(conversationId, (conversation) => ({
            ...conversation,
            backendId,
          }));
        }
        activeRequestRef.current = { conversationId, backendId, requestId };

        const generator = streamMessage(backendId, trimmed, {
          requestId,
          signal: controller.signal,
        });

        let result = await generator.next();
        while (!result.done) {
          const event = result.value;
          if (event.kind === "token") {
            const token = String(event.data.text ?? "");
            if (token) {
              assistantContent = appendStreamingToken(assistantContent, token);
              const latestContent = assistantContent;
              updateConversation(conversationId, (conversation) => ({
                ...conversation,
                messages: conversation.messages.map((message) =>
                  message.id === assistantMessage.id
                    ? { ...message, content: latestContent }
                    : message,
                ),
              }));
            }
          }
          result = await generator.next();
        }

        const doneResult = result.value;
        if (!doneResult) {
          throw new Error("Adèle did not finish responding.");
        }

        const finalContent = doneResult.assistant_message.content || assistantContent;
        updateConversation(conversationId, (conversation) => ({
          ...conversation,
          messages: conversation.messages.map((message) =>
            message.id === assistantMessage.id
              ? {
                  ...message,
                  id: doneResult.assistant_message.id,
                  content: finalContent,
                  createdAt: doneResult.assistant_message.created_at,
                }
              : message,
          ),
          updatedAt: doneResult.assistant_message.created_at,
        }));
      } catch (sendError) {
        const wasCancelled =
          sendError instanceof StreamCancelledError ||
          controller.signal.aborted ||
          (sendError instanceof Error && sendError.name === "AbortError");

        if (wasCancelled) {
          // Stop discards the in-progress reply entirely, matching mobile's
          // ChatScreen: a stopped generation is not a partial answer.
          updateConversation(conversationId, (conversation) => ({
            ...conversation,
            messages: conversation.messages.filter(
              (message) => message.id !== assistantMessage.id,
            ),
          }));
        } else if (!assistantContent.trim()) {
          updateConversation(conversationId, (conversation) => ({
            ...conversation,
            messages: conversation.messages.filter(
              (message) => message.id !== assistantMessage.id,
            ),
          }));
          setError(getApiErrorMessage(sendError));
        }
      } finally {
        setIsTyping(false);
        abortControllerRef.current = null;
        activeRequestRef.current = null;
      }
    },
    [activeConversation, isTyping, updateConversation],
  );

  const stopGenerating = useCallback(() => {
    abortControllerRef.current?.abort();
    const active = activeRequestRef.current;
    if (active) {
      void cancelGeneration(active.backendId, active.requestId).catch(() => {
        // Local abort already stopped rendering; the server-side cancel is best-effort.
      });
    }
  }, []);

  const startNewConversation = useCallback(() => {
    const conversation = createLocalConversation();
    setConversations((current) => [conversation, ...current]);
    setActiveConversationId(conversation.id);
  }, []);

  const openConversation = useCallback((conversationId: string) => {
    setActiveConversationId(conversationId);
  }, []);

  const renameConversation = useCallback((conversationId: string, title: string) => {
    const trimmed = title.trim();

    if (!trimmed) {
      return;
    }

    updateConversation(conversationId, (conversation) => ({
      ...conversation,
      title: trimmed,
      updatedAt: new Date().toISOString(),
    }));
  }, [updateConversation]);

  const deleteConversation = useCallback(
    (conversationId: string) => {
      setConversations((current) => {
        const remaining = current.filter(
          (conversation) => conversation.id !== conversationId,
        );
        const nextConversations = remaining.length > 0 ? remaining : [createLocalConversation()];

        if (conversationId === activeConversationId) {
          setActiveConversationId(nextConversations[0].id);
        }

        return nextConversations;
      });
    },
    [activeConversationId],
  );

  return {
    activeConversation,
    conversations,
    deleteConversation,
    error,
    isLoading,
    isTyping,
    openConversation,
    renameConversation,
    sendMessage,
    startNewConversation,
    stopGenerating,
    wardrobe,
  };
}
