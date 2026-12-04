import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import {
  appendStreamingToken,
  cancelGeneration,
  createConversation,
  deleteConversation as deleteConversationApi,
  getConversation,
  listConversations,
  type MessageResponse,
  renameConversation as renameConversationApi,
  type ConversationSummary,
  streamMessage,
  StreamCancelledError,
} from "../services/conversationService";
import {
  buildVacationNotice,
  isConnectionFailure,
  isVacationNoticeText,
  vacationBeat,
  vacationNoteMessage,
  vacationPhotoMessage,
} from "../components/stylist/vacationNotice";
import { getApiErrorMessage } from "../services/http";
import { getProfileSnapshot } from "../services/profileService";
import type { Category } from "../types/category";
import type { ClothingItem } from "../types/clothingItem";
import type { StylistConversation, StylistMessage } from "../types/stylist";
import type {
  AdelleStructuredResponse,
  FollowUpSuggestion,
  GeneratedOutfitRecommendation,
} from "../types/stylistResponse";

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
    title,
    updatedAt: now,
    messagesLoaded: true,
  };
}

function mapSummaryToConversation(summary: ConversationSummary): StylistConversation {
  return {
    id: summary.id,
    backendId: summary.id,
    title: summary.title,
    updatedAt: summary.updated_at,
    messages: [],
    messagesLoaded: false,
  };
}

/**
 * Prefer the backend's fully assembled outfit card; fall back to a minimal
 * card built from recommended item ids + the explanation summary so a card
 * still renders for responses that only populated the older recommendation
 * fields (mirrors mobile's chatUtils.extractGeneratedOutfit fallback).
 */
function extractGeneratedOutfit(
  structured: AdelleStructuredResponse | null | undefined,
): GeneratedOutfitRecommendation | null {
  if (!structured) {
    return null;
  }
  if (structured.generated_outfit) {
    return structured.generated_outfit;
  }
  const itemIds = structured.recommended_item_ids ?? [];
  if (itemIds.length === 0) {
    return null;
  }
  return {
    item_ids: itemIds,
    reasoning_summary: structured.explainability?.summary ?? null,
    generated_from: ["fallback"],
  };
}

function extractFollowUpSuggestions(
  structured: AdelleStructuredResponse | null | undefined,
): FollowUpSuggestion[] {
  return structured?.follow_up_suggestions ?? [];
}

function mapMessageResponse(message: MessageResponse): StylistMessage {
  return {
    id: message.id,
    content: message.content,
    createdAt: message.created_at,
    role: message.role === "user" ? "user" : "assistant",
    outfit: extractGeneratedOutfit(message.structured_payload),
    followUpSuggestions: extractFollowUpSuggestions(message.structured_payload),
  };
}

function createLocalMessage(
  role: StylistMessage["role"],
  content: string,
  extras?: Partial<Pick<StylistMessage, "imageSrc" | "imageAlt" | "link" | "statusLabel">>,
): StylistMessage {
  return {
    id: `${role}-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    content,
    createdAt: new Date().toISOString(),
    role,
    ...extras,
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

  useEffect(() => {
    let isMounted = true;

    async function loadConversationHistory(): Promise<void> {
      try {
        const result = await listConversations();

        if (!isMounted || result.items.length === 0) {
          return;
        }

        const mapped = result.items.map(mapSummaryToConversation);
        const mostRecentId = mapped[0].id;
        setConversations(mapped);
        setActiveConversationId(mostRecentId);

        const detail = await getConversation(mostRecentId);

        if (!isMounted) {
          return;
        }

        setConversations((current) =>
          current.map((conversation) =>
            conversation.id === mostRecentId
              ? {
                  ...conversation,
                  messages: detail.messages.map(mapMessageResponse),
                  messagesLoaded: true,
                }
              : conversation,
          ),
        );
      } catch (loadError) {
        if (isMounted) {
          setError(getApiErrorMessage(loadError));
        }
      }
    }

    void loadConversationHistory();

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

      const controller = new AbortController();
      abortControllerRef.current = controller;
      const requestId = `web-${Date.now()}-${Math.random().toString(16).slice(2)}`;

      let assistantContent = "";
      let assistantLocalId: string | null = null;

      const dropPlaceholder = () => {
        if (!assistantLocalId) {
          return;
        }
        const localId = assistantLocalId;
        assistantLocalId = null;
        updateConversation(conversationId, (conversation) => ({
          ...conversation,
          messages: conversation.messages.filter((message) => message.id !== localId),
        }));
      };

      const ensureAssistant = (text: string) => {
        if (!assistantLocalId) {
          const created = createLocalMessage("assistant", text);
          assistantLocalId = created.id;
          updateConversation(conversationId, (conversation) => ({
            ...conversation,
            messages: [...conversation.messages, created],
          }));
          return;
        }
        const localId = assistantLocalId;
        updateConversation(conversationId, (conversation) => ({
          ...conversation,
          messages: conversation.messages.map((message) =>
            message.id === localId ? { ...message, content: text } : message,
          ),
        }));
      };

      const presentVacation = async (alreadyVisible: boolean) => {
        const notice = buildVacationNotice(trimmed);
        if (!alreadyVisible) {
          dropPlaceholder();
          await vacationBeat();
          const photo = vacationPhotoMessage(notice, new Date().toISOString());
          updateConversation(conversationId, (conversation) => ({
            ...conversation,
            messages: [...conversation.messages, photo],
            updatedAt: photo.createdAt,
          }));
          await vacationBeat();
          const note = vacationNoteMessage(notice, new Date().toISOString());
          updateConversation(conversationId, (conversation) => ({
            ...conversation,
            messages: [...conversation.messages, note],
            updatedAt: note.createdAt,
          }));
          return;
        }

        const localId = assistantLocalId;
        const photo = vacationPhotoMessage(notice, new Date().toISOString());
        const note = vacationNoteMessage(notice, new Date().toISOString());
        updateConversation(conversationId, (conversation) => ({
          ...conversation,
          messages: conversation.messages.flatMap((message) =>
            message.id === localId ? [photo, { ...note, id: message.id }] : [message],
          ),
          updatedAt: note.createdAt,
        }));
      };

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
              ensureAssistant(assistantContent);
            }
          }
          result = await generator.next();
        }

        const doneResult = result.value;
        if (!doneResult) {
          throw new Error("Adèle did not finish responding.");
        }

        const finalContent = doneResult.assistant_message.content || assistantContent;
        if (isVacationNoticeText(finalContent)) {
          await presentVacation(Boolean(assistantContent.trim()));
        } else {
          const outfit = extractGeneratedOutfit(doneResult.structured_response);
          const followUpSuggestions = extractFollowUpSuggestions(doneResult.structured_response);
          if (!assistantLocalId) {
            ensureAssistant(finalContent);
          }
          const localId = assistantLocalId;
          updateConversation(conversationId, (conversation) => ({
            ...conversation,
            messages: conversation.messages.map((message) =>
              message.id === localId
                ? {
                    ...message,
                    id: doneResult.assistant_message.id,
                    content: finalContent,
                    createdAt: doneResult.assistant_message.created_at,
                    outfit,
                    followUpSuggestions,
                  }
                : message,
            ),
            updatedAt: doneResult.assistant_message.created_at,
          }));
        }
      } catch (sendError) {
        const wasCancelled =
          sendError instanceof StreamCancelledError ||
          controller.signal.aborted ||
          (sendError instanceof Error && sendError.name === "AbortError");

        if (wasCancelled) {
          // Stop discards the in-progress reply entirely, matching mobile's
          // ChatScreen: a stopped generation is not a partial answer.
          dropPlaceholder();
        } else if (!assistantContent.trim()) {
          if (isConnectionFailure(sendError)) {
            await presentVacation(false);
          } else {
            dropPlaceholder();
            setError(getApiErrorMessage(sendError));
          }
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

  const openConversation = useCallback(
    (conversationId: string) => {
      setActiveConversationId(conversationId);

      const target = conversations.find((conversation) => conversation.id === conversationId);

      if (target && !target.messagesLoaded && target.backendId) {
        void getConversation(target.backendId)
          .then((detail) => {
            updateConversation(conversationId, (conversation) => ({
              ...conversation,
              messages: detail.messages.map(mapMessageResponse),
              messagesLoaded: true,
            }));
          })
          .catch((loadError) => {
            setError(getApiErrorMessage(loadError));
          });
      }
    },
    [conversations, updateConversation],
  );

  const renameConversation = useCallback(
    (conversationId: string, title: string) => {
      const trimmed = title.trim();

      if (!trimmed) {
        return;
      }

      const target = conversations.find((conversation) => conversation.id === conversationId);
      const previousTitle = target?.title ?? trimmed;

      updateConversation(conversationId, (conversation) => ({
        ...conversation,
        title: trimmed,
        updatedAt: new Date().toISOString(),
      }));

      if (target?.backendId) {
        void renameConversationApi(target.backendId, trimmed).catch((renameError) => {
          updateConversation(conversationId, (conversation) => ({
            ...conversation,
            title: previousTitle,
          }));
          setError(getApiErrorMessage(renameError));
        });
      }
    },
    [conversations, updateConversation],
  );

  const deleteConversation = useCallback(
    (conversationId: string) => {
      const target = conversations.find((conversation) => conversation.id === conversationId);

      function removeLocally(): void {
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
      }

      if (target?.backendId) {
        void deleteConversationApi(target.backendId)
          .then(removeLocally)
          .catch((deleteError) => {
            setError(getApiErrorMessage(deleteError));
          });
      } else {
        removeLocally();
      }
    },
    [activeConversationId, conversations],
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
