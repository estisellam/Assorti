import { Ionicons } from "@expo/vector-icons";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ActivityIndicator,
  FlatList,
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";

import { useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import * as SecureStore from "expo-secure-store";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import type { MainTabParamList, RootStackParamList } from "../navigation/types";

import { useAccessibility } from "../accessibility";
import { chatService, wardrobeService } from "../api";
import {
  detectLanguage,
  appendStreamingToken,
  extractGeneratedOutfit,
  extractOutfitFromMessage,
  mergeClothingItems,
} from "../api/chatUtils";
import { useLayout } from "../hooks/useLayout";
import { ApiError, UserCancelledError } from "../api/client";
import type { ClothingItem, GeneratedOutfitRecommendation, Message } from "../api/types";
import { getLocaleDirection } from "../locales";
import { AdeleAvatar } from "../components/chat/AdeleAvatar";
import { OutfitRecommendationCard } from "../components/chat/OutfitRecommendationCard";
import { QuickActionBar, type QuickActionKey } from "../components/chat/QuickActionBar";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { AccessibleTextInput } from "../components/ui/AccessibleTextInput";
import { BrandLogo } from "../components/ui/BrandLogo";
import { colors, radius, spacing } from "../theme";

type ChatRow = {
  id: string;
  message: Message;
  outfit?: GeneratedOutfitRecommendation | null;
};

const ACTIVE_CONVERSATION_KEY = "assorti_active_conversation";

export default function ChatScreen() {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const layout = useLayout();
  const route = useRoute<RouteProp<MainTabParamList, "Chat">>();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const initialPrompt = route.params?.initialPrompt;
  const mustIncludeItemIds = route.params?.mustIncludeItemIds;
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [rows, setRows] = useState<ChatRow[]>([]);
  const [draft, setDraft] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [streamingAssistantId, setStreamingAssistantId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retryPrompt, setRetryPrompt] = useState<string | null>(null);
  const [itemsById, setItemsById] = useState<Record<string, ClothingItem>>({});
  const listRef = useRef<FlatList<ChatRow>>(null);
  const hydratedRef = useRef(false);
  const creatingConversationRef = useRef(false);
  const abortRef = useRef<AbortController | null>(null);
  const generationRef = useRef(0);
  const pinToBottomRef = useRef(true);
  const [showJumpToLatest, setShowJumpToLatest] = useState(false);

  const refreshWardrobe = useCallback(async (itemIds?: string[]) => {
    try {
      const wardrobe = await wardrobeService.listItems();
      setItemsById((current) => mergeClothingItems(current, wardrobe.items));
      if (itemIds?.length) {
        const missing = itemIds.some((id) => !wardrobe.items.find((item) => item.id === id));
        if (missing) {
          const allItems = await wardrobeService.listItems();
          setItemsById((current) => mergeClothingItems(current, allItems.items));
        }
      }
    } catch {
      // Cards still render with placeholders when wardrobe fetch fails.
    }
  }, []);

  useEffect(() => {
    void refreshWardrobe();
  }, [refreshWardrobe]);

  useEffect(() => {
    if (hydratedRef.current) {
      return;
    }
    hydratedRef.current = true;
    void (async () => {
      try {
        const storedId = await SecureStore.getItemAsync(ACTIVE_CONVERSATION_KEY);
        if (!storedId) {
          return;
        }
        const detail = await chatService.getConversation(storedId);
        setConversationId(detail.id);
        setRows(
          detail.messages.map((message) => ({
            id: message.id,
            message,
            outfit: extractOutfitFromMessage(message),
          })),
        );
      } catch {
        await SecureStore.deleteItemAsync(ACTIVE_CONVERSATION_KEY).catch(() => undefined);
      }
    })();
  }, []);

  const stopGenerating = useCallback(async () => {
    abortRef.current?.abort();
    const activeId = conversationId;
    const requestId = `gen-${generationRef.current}`;
    if (activeId) {
      try {
        await chatService.cancelGeneration(activeId, requestId);
      } catch {
        // Client abort is enough when the server has already finished.
      }
    }
  }, [conversationId]);

  const startNewConversation = useCallback(async () => {
    if (creatingConversationRef.current) {
      return;
    }
    if (isStreaming) {
      await stopGenerating();
    }
    generationRef.current += 1;
    creatingConversationRef.current = true;
    try {
      const created = await chatService.createConversation(t("chat.defaultTitle"));
      setConversationId(created.id);
      setRows([]);
      setError(null);
      setIsStreaming(false);
      setStreamingAssistantId(null);
      await SecureStore.setItemAsync(ACTIVE_CONVERSATION_KEY, created.id);
    } finally {
      creatingConversationRef.current = false;
    }
  }, [isStreaming, stopGenerating, t]);
  const consumedPromptRef = useRef<string | null>(null);

  const ensureConversation = useCallback(async () => {
    if (conversationId) {
      return conversationId;
    }
    const created = await chatService.createConversation(t("chat.defaultTitle"));
    setConversationId(created.id);
    await SecureStore.setItemAsync(ACTIVE_CONVERSATION_KEY, created.id);
    return created.id;
  }, [conversationId, t]);

  const appendAssistantToken = useCallback((messageId: string, token: string) => {
    setRows((current) =>
      current.map((row) => {
        if (row.message.id !== messageId) {
          return row;
        }
        return {
          ...row,
          message: {
            ...row.message,
            content: appendStreamingToken(row.message.content, token),
          },
        };
      }),
    );
  }, []);

  const finalizeAssistantRow = useCallback(
    (
      assistantId: string,
      doneResponse: Awaited<ReturnType<typeof chatService.sendMessage>>,
    ) => {
      const generatedOutfit = extractGeneratedOutfit(doneResponse);
      const assistantText = doneResponse.assistant_message.content;

      setRows((current) =>
        current.map((row) => {
          if (row.message.id !== assistantId) {
            return row;
          }
          return {
            ...row,
            message: {
              ...doneResponse.assistant_message,
              content: assistantText || row.message.content,
            },
            outfit: generatedOutfit,
          };
        }),
      );

      if (generatedOutfit?.item_ids.length) {
        void refreshWardrobe(generatedOutfit.item_ids);
      }
    },
    [refreshWardrobe],
  );

  const sendPrompt = useCallback(
    async (content: string, actionKey?: QuickActionKey, mustIncludeItemIds?: string[]) => {
      const trimmed = content.trim();
      if (!trimmed || isStreaming) {
        return;
      }
      const generationId = generationRef.current + 1;
      generationRef.current = generationId;
      const requestId = `gen-${generationId}`;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      setError(null);
      setRetryPrompt(null);
      setStreamStatus(null);
      setIsStreaming(true);
      setDraft("");
      pinToBottomRef.current = true;

      const userMessage: Message = {
        id: `local-user-${Date.now()}`,
        role: "user",
        content: trimmed,
        created_at: new Date().toISOString(),
      };
      const assistantId = `assistant-${Date.now()}`;
      const assistantPlaceholder: Message = {
        id: assistantId,
        role: "assistant",
        content: "",
        created_at: new Date().toISOString(),
      };
      setStreamingAssistantId(assistantId);
      setRows((current) => [
        ...current,
        { id: userMessage.id, message: userMessage },
        { id: assistantId, message: assistantPlaceholder, outfit: null },
      ]);

      let receivedStreamTokens = false;
      try {
        const activeConversationId = await ensureConversation();
        if (generationRef.current !== generationId) {
          return;
        }
        const streamOptions = {
          request_id: requestId,
          ...(actionKey ? { explicit_intent: "outfit_recommendation" as const } : {}),
          ...(mustIncludeItemIds?.length ? { must_include_item_ids: mustIncludeItemIds } : {}),
        };

        const generator = chatService.streamMessage(
          activeConversationId,
          trimmed,
          (event) => {
            if (generationRef.current !== generationId) {
              return;
            }
            const eventRequestId = String(event.data.request_id ?? "");
            if (eventRequestId && eventRequestId !== requestId) {
              return;
            }
            if (event.kind === "status") {
              const stage = String(event.data.stage ?? "");
              if (stage === "composing") {
                setStreamStatus(t("chat.thinking"));
              }
            }
          },
          streamOptions,
          controller.signal,
        );

        let doneResponse: Awaited<ReturnType<typeof chatService.sendMessage>> | undefined;
        while (true) {
          const { value, done } = await generator.next();
          if (generationRef.current !== generationId) {
            return;
          }
          if (done) {
            if (value) {
              doneResponse = value;
            }
            break;
          }
          if (value.kind === "cancelled") {
            throw new UserCancelledError();
          }
          if (value.kind === "token") {
            const tokenRequestId = String(value.data.request_id ?? "");
            if (tokenRequestId && tokenRequestId !== requestId) {
              continue;
            }
            const token = String(value.data.text ?? "");
            if (token) {
              receivedStreamTokens = true;
              appendAssistantToken(assistantId, token);
            }
          } else if (value.kind === "done") {
            const doneRequestId = String(value.data.request_id ?? "");
            if (doneRequestId && doneRequestId !== requestId) {
              continue;
            }
            doneResponse = value.data as unknown as Awaited<
              ReturnType<typeof chatService.sendMessage>
            >;
          }
        }

        if (!doneResponse && !controller.signal.aborted) {
          try {
            doneResponse = await chatService.sendMessage(activeConversationId, trimmed, streamOptions);
          } catch {
            if (!receivedStreamTokens) {
              throw new Error("missing_response");
            }
          }
        }

        if (generationRef.current !== generationId) {
          return;
        }
        if (doneResponse) {
          setError(null);
          setRetryPrompt(null);
          finalizeAssistantRow(assistantId, doneResponse);
        }
      } catch (err) {
        if (err instanceof UserCancelledError || (err as Error)?.name === "UserCancelledError") {
          setRows((current) => current.filter((row) => row.message.id !== assistantId));
          return;
        }
        if (generationRef.current !== generationId) {
          return;
        }
        let hadContent = false;
        setRows((current) => {
          const existing = current.find((row) => row.message.id === assistantId);
          hadContent = Boolean(existing?.message.content);
          if (hadContent) {
            return current;
          }
          return current.filter((row) => row.message.id !== assistantId);
        });
        if (!hadContent && !receivedStreamTokens) {
          const mapped = mapChatError(err, t);
          setError(mapped);
          setRetryPrompt(trimmed);
        }
      } finally {
        if (generationRef.current === generationId) {
          setIsStreaming(false);
          setStreamingAssistantId(null);
          setStreamStatus(null);
          if (pinToBottomRef.current) {
            requestAnimationFrame(() => listRef.current?.scrollToEnd({ animated: true }));
          }
        }
      }
    },
    [appendAssistantToken, ensureConversation, finalizeAssistantRow, isStreaming, t],
  );

  useEffect(() => {
    const consumeKey = `${initialPrompt ?? ""}|${(mustIncludeItemIds ?? []).join(",")}`;
    if (!initialPrompt || consumedPromptRef.current === consumeKey) {
      return;
    }
    consumedPromptRef.current = consumeKey;
    void sendPrompt(initialPrompt, "todayLook", mustIncludeItemIds);
  }, [initialPrompt, mustIncludeItemIds, sendPrompt]);

  const appDirection = getLocaleDirection(i18n.language);
  const isRtlApp = appDirection === "rtl";

  const renderRow = useCallback(
    ({ item }: { item: ChatRow }) => {
      const isUser = item.message.role === "user";
      const isThinking =
        isStreaming &&
        item.message.id === streamingAssistantId &&
        !item.message.content &&
        !item.outfit;
      const generatingLabel = streamStatus ?? t("chat.thinking");
      const messageLang = detectLanguage(item.message.content);
      const isRtl = messageLang !== "en";
      const rowAlign = isUser
        ? isRtlApp
          ? "flex-start"
          : "flex-end"
        : isRtlApp
          ? "flex-end"
          : "flex-start";

      return (
        <View style={[styles.rowWrap, { alignSelf: rowAlign, maxWidth: layout.chatBubbleMaxWidth }]}>
          <View style={[styles.bubbleRow, { flexDirection: isRtlApp ? "row-reverse" : "row" }]}>
            {!isUser ? <AdeleAvatar size={32} /> : null}
            <View
              style={[
                styles.bubble,
                isUser
                  ? { backgroundColor: palette.button.primary }
                  : {
                      backgroundColor: palette.surface,
                      borderWidth: 1,
                      borderColor: palette.border,
                    },
              ]}
              accessibilityRole="text"
            >
              {isThinking ? (
                <View style={styles.thinkingRow}>
                  <View style={styles.skeletonDots}>
                    <ActivityIndicator size="small" color={palette.text.secondary} />
                  </View>
                  <AccessibleText variant="md" colorVariant="secondary" style={styles.bubbleText}>
                    {generatingLabel}
                  </AccessibleText>
                </View>
              ) : (
                <AccessibleText
                  variant="md"
                  colorVariant={isUser ? "inverse" : "primary"}
                  style={[
                    styles.bubbleText,
                    isRtl ? styles.rtlText : styles.ltrText,
                  ]}
                >
                  {item.message.content}
                </AccessibleText>
              )}
            </View>
          </View>

          {!isUser && item.outfit ? (
            <OutfitRecommendationCard
              outfit={item.outfit}
              itemsById={itemsById}
              conversationId={conversationId}
              onRefine={(prompt) => void sendPrompt(prompt)}
              onItemPress={(itemId) => navigation.navigate("ClothingDetail", { itemId })}
            />
          ) : null}
        </View>
      );
    },
    [
      layout.chatBubbleMaxWidth,
      sendPrompt,
      isRtlApp,
      isStreaming,
      itemsById,
      palette.border,
      palette.button.primary,
      palette.surface,
      palette.text.secondary,
      streamStatus,
      streamingAssistantId,
      t,
    ],
  );

  const listData = useMemo(() => rows, [rows]);
  const showWelcome = rows.length === 0 && !isStreaming;
  const draftDirection = draft ? (detectLanguage(draft) === "en" ? "ltr" : "rtl") : appDirection;
  const isRtlDraft = draftDirection === "rtl";
  const composerPlaceholder = isStreaming
    ? t("chat.composerBusy")
    : t("chat.placeholder");

  return (
    <View style={[styles.safe, { backgroundColor: palette.background }]}>
      <View style={[styles.chatHeader, { borderBottomColor: palette.border, paddingTop: layout.insets.top + spacing.xs }]}>
        <View style={[styles.chatIdentityRow, { flexDirection: isRtlApp ? "row-reverse" : "row" }]}>
          <AdeleAvatar size={40} />
          <View style={styles.chatIdentityCopy}>
            <BrandLogo size="header" />
            <AccessibleText variant="lg" weight="bold" numberOfLines={1}>
              {t("chat.title")}
            </AccessibleText>
            <AccessibleText variant="sm" colorVariant="secondary" numberOfLines={1}>
              {t("chat.subtitle")}
            </AccessibleText>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("chat.newChat")}
            accessibilityHint={t("chat.newChatHint")}
            onPress={() => void startNewConversation()}
            style={[styles.newChatIconButton, { borderColor: palette.border, backgroundColor: palette.surface }]}
            hitSlop={8}
          >
            <Ionicons name="add-outline" size={22} color={colors.blush} />
          </Pressable>
        </View>
      </View>
      <KeyboardAvoidingView
        style={styles.flex}
        behavior={Platform.OS === "ios" ? "padding" : "padding"}
        keyboardVerticalOffset={layout.keyboardVerticalOffset}
      >
        {showWelcome ? (
          <ScrollView contentContainerStyle={styles.welcome} keyboardShouldPersistTaps="handled">
            <AdeleAvatar size={64} />
            <AccessibleText
              variant="lg"
              weight="semiBold"
              style={[styles.welcomeHello, { writingDirection: appDirection }]}
            >
              {t("chat.welcomeHello")}
            </AccessibleText>
            <AccessibleText
              variant="md"
              colorVariant="secondary"
              style={[styles.welcomePrompt, { writingDirection: appDirection }]}
            >
              {t("chat.welcomePrompt")}
            </AccessibleText>
            <QuickActionBar onSelect={(prompt, key) => void sendPrompt(prompt, key)} disabled={isStreaming} />
            <AccessibleText
              variant="sm"
              colorVariant="secondary"
              style={[styles.welcomePrompt, { writingDirection: appDirection }]}
            >
              {t("chat.aiDisclosure")}
            </AccessibleText>
          </ScrollView>
        ) : (
          <View style={styles.flex}>
            <FlatList
              ref={listRef}
              data={listData}
              renderItem={renderRow}
              keyExtractor={(item) => item.id}
              contentContainerStyle={styles.listContent}
              onScroll={(event) => {
                const { contentOffset, contentSize, layoutMeasurement } = event.nativeEvent;
                const distance = contentSize.height - layoutMeasurement.height - contentOffset.y;
                const nearBottom = distance < 120;
                pinToBottomRef.current = nearBottom;
                setShowJumpToLatest(!nearBottom && rows.length > 3 && distance > 180);
              }}
              scrollEventThrottle={16}
              onContentSizeChange={() => {
                if (pinToBottomRef.current) {
                  listRef.current?.scrollToEnd({ animated: true });
                }
              }}
            />
            {showJumpToLatest ? (
              <Pressable
                onPress={() => {
                  pinToBottomRef.current = true;
                  setShowJumpToLatest(false);
                  listRef.current?.scrollToEnd({ animated: true });
                }}
                accessibilityRole="button"
                accessibilityLabel={t("chat.jumpToLatest")}
                style={[styles.jumpLatest, { backgroundColor: palette.surface, borderColor: palette.border }]}
              >
                <Ionicons name="arrow-down" size={14} color={colors.blush} />
                <AccessibleText variant="sm" weight="semiBold">
                  {t("chat.jumpToLatest")}
                </AccessibleText>
              </Pressable>
            ) : null}
          </View>
        )}
        {error ? (
          <Pressable
            onPress={() => retryPrompt && void sendPrompt(retryPrompt)}
            accessibilityRole="button"
            accessibilityLabel={error}
            accessibilityHint={t("chat.retryHint")}
            style={styles.errorBanner}
          >
            <AccessibleText variant="sm" colorVariant="error" style={styles.error}>
              {error}
            </AccessibleText>
          </Pressable>
        ) : null}
        <View
          style={[
            styles.composer,
            {
              borderTopColor: palette.border,
              backgroundColor: palette.background,
              flexDirection: isRtlApp ? "row-reverse" : "row",
            },
          ]}
        >
          <AccessibleTextInput
            value={draft}
            onChangeText={setDraft}
            placeholder={composerPlaceholder}
            label={t("chat.placeholder")}
            style={[
              styles.input,
              { maxHeight: layout.composerMaxHeight, writingDirection: draftDirection },
              isRtlDraft ? styles.rtlText : styles.ltrText,
            ]}
            textAlign={isRtlDraft ? "right" : "left"}
            multiline
            editable={!isStreaming}
          />
          {isStreaming ? (
            <AccessibleButton
              accessibilityLabel={t("chat.stop")}
              accessibilityHint={t("chat.stopHint")}
              onPress={() => void stopGenerating()}
              containerStyle={styles.stopButton}
            >
              <View style={styles.stopInner}>
                <Ionicons name="stop" size={16} color={colors.text.inverse} />
                <AccessibleText variant="sm" colorVariant="inverse" weight="semiBold">
                  {t("chat.stop")}
                </AccessibleText>
              </View>
            </AccessibleButton>
          ) : (
            <AccessibleButton
              accessibilityLabel={t("chat.send")}
              accessibilityHint={t("chat.sendHint")}
              onPress={() => sendPrompt(draft)}
              disabled={!draft.trim()}
              containerStyle={styles.sendButton}
            >
              <AccessibleText variant="sm" colorVariant="inverse" weight="semiBold">
                {t("chat.send")}
              </AccessibleText>
            </AccessibleButton>
          )}
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.background,
  },
  chatHeader: {
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.xs,
    borderBottomWidth: StyleSheet.hairlineWidth,
  },
  chatIdentityRow: {
    alignItems: "center",
    gap: spacing.sm,
    minHeight: 48,
  },
  chatIdentityCopy: {
    flex: 1,
    minWidth: 0,
  },
  newChatIconButton: {
    width: 44,
    height: 44,
    borderRadius: radius.pill,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  flex: {
    flex: 1,
  },
  welcome: {
    flexGrow: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
    gap: spacing.sm,
  },
  welcomeHello: {
    textAlign: "center",
    marginTop: spacing.md,
  },
  welcomePrompt: {
    textAlign: "center",
  },
  listContent: {
    flexGrow: 0,
    paddingTop: spacing.md,
    paddingHorizontal: 12,
    paddingBottom: 12,
  },
  jumpLatest: {
    position: "absolute",
    alignSelf: "center",
    bottom: 18,
    zIndex: 3,
    minHeight: 44,
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    borderWidth: 1,
    borderRadius: 20,
    paddingHorizontal: 12,
    paddingVertical: 9,
  },
  stopButton: {
    minWidth: 96,
  },
  stopInner: {
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
  },
  rowWrap: {
    marginVertical: 6,
  },
  bubbleRow: {
    alignItems: "flex-end",
    gap: 8,
  },
  bubble: {
    borderRadius: 14,
    padding: 12,
    flexShrink: 1,
  },
  bubbleText: {},
  rtlText: {
    textAlign: "right",
    writingDirection: "rtl",
  },
  ltrText: {
    textAlign: "left",
    writingDirection: "ltr",
  },
  thinkingRow: {
    flexDirection: "row-reverse",
    alignItems: "center",
    gap: 8,
  },
  skeletonDots: {
    minWidth: 20,
  },
  composer: {
    alignItems: "flex-end",
    gap: 8,
    padding: 12,
    borderTopWidth: 1,
  },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 120,
    borderWidth: 1,
    borderRadius: 12,
    paddingHorizontal: 12,
    paddingVertical: 10,
  },
  sendButton: {
    minWidth: 72,
  },
  errorBanner: {
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.xs,
  },
  error: {
    textAlign: "center",
  },
});

function mapChatError(err: unknown, t: (key: string) => string): string {
  if (err instanceof ApiError) {
    return err.message;
  }
  const name = (err as Error)?.name;
  if (name === "TypeError" || name === "NetworkError") {
    return t("errors.network");
  }
  if (name === "AbortError") {
    return t("errors.timeout");
  }
  return t("chat.sendError");
}
