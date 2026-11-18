import { useCallback, useEffect, useMemo, useState } from "react";

import { AIService, type StylistConversation, type StylistMessage } from "../services/aiService";
import { getApiErrorMessage } from "../services/http";
import { getProfileSnapshot } from "../services/profileService";
import type { Category } from "../types/category";
import type { ClothingItem } from "../types/clothingItem";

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
}

const assistantIntro: StylistMessage = {
  id: "assistant-intro",
  content:
    "Tell me where you are going, how you want to feel, and any pieces you want to wear. I will shape the look around your wardrobe.",
  createdAt: new Date().toISOString(),
  role: "assistant",
};

function createConversation(title = "New styling session"): StylistConversation {
  const now = new Date().toISOString();

  return {
    id: `conversation-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    messages: [assistantIntro],
    recommendations: [],
    title,
    updatedAt: now,
  };
}

function createUserMessage(content: string): StylistMessage {
  return {
    id: `user-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    content,
    createdAt: new Date().toISOString(),
    role: "user",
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
    createConversation(),
  ]);
  const [activeConversationId, setActiveConversationId] = useState(
    () => conversations[0].id,
  );
  const [isLoading, setIsLoading] = useState(true);
  const [isTyping, setIsTyping] = useState(false);
  const [error, setError] = useState<string | null>(null);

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
      const userMessage = createUserMessage(trimmed);
      const isFirstUserMessage =
        activeConversation.messages.filter((message) => message.role === "user")
          .length === 0;

      updateConversation(conversationId, (conversation) => ({
        ...conversation,
        messages: [...conversation.messages, userMessage],
        title: isFirstUserMessage
          ? getConversationTitle(trimmed)
          : conversation.title,
        updatedAt: userMessage.createdAt,
      }));

      setIsTyping(true);
      setError(null);

      try {
        const response = await AIService.sendMessage({
          conversationId,
          message: trimmed,
          wardrobe,
        });

        updateConversation(conversationId, (conversation) => ({
          ...conversation,
          messages: [...conversation.messages, response.message],
          recommendations: response.recommendations,
          updatedAt: response.message.createdAt,
        }));
      } catch (sendError) {
        setError(getApiErrorMessage(sendError));
      } finally {
        setIsTyping(false);
      }
    },
    [activeConversation, isTyping, updateConversation, wardrobe],
  );

  const startNewConversation = useCallback(() => {
    const conversation = createConversation();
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
        const nextConversations = remaining.length > 0 ? remaining : [createConversation()];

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
    wardrobe,
  };
}
