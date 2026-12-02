import { Plus } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import type { StylistConversation, StylistMessage } from "../../types/stylist";
import { AdeleAvatar } from "../common/AdeleAvatar";
import { useToast } from "../../contexts/ToastContext";
import { ChatMessage } from "./ChatMessage";
import { SuggestionChip } from "./SuggestionChip";
import { TypingIndicator } from "./TypingIndicator";
import { vacationPresenceLine, withVacationBeats } from "./vacationNotice";
import styles from "./ChatWindow.module.css";

function isVisibleMessage(message: StylistMessage): boolean {
  return Boolean(message.content.trim() || message.imageSrc || message.outfit || message.link);
}

const starterPromptKeys = [
  "chat.promptToday",
  "chat.promptMeeting",
  "chat.promptSummer",
  "chat.promptElegant",
] as const;

interface ChatWindowProps {
  conversation: StylistConversation;
  error: string | null;
  isTyping: boolean;
  knownPieceCount: number;
  onNewConversation: () => void;
  onSendMessage: (message: string) => Promise<void>;
  onStop: () => void;
}

export function ChatWindow({
  conversation,
  error,
  isTyping,
  knownPieceCount,
  onNewConversation,
  onSendMessage,
  onStop,
}: ChatWindowProps) {
  const [draft, setDraft] = useState("");
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
  const { showToast } = useToast();
  const { t } = useTranslation();
  const hasUserMessages = conversation.messages.some(
    (message) => message.role === "user",
  );

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [conversation.messages, isTyping]);

  async function submitDraft(): Promise<void> {
    const message = draft.trim();

    if (!message) {
      return;
    }

    setDraft("");
    await onSendMessage(message);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    await submitDraft();
  }

  const visibleMessages = withVacationBeats(conversation.messages).filter(isVisibleMessage);
  const lastAssistantMessage = [...visibleMessages]
    .reverse()
    .find((message) => message.role === "assistant" && message.content.trim());
  const away = [...visibleMessages].reverse().find((message) => message.statusLabel);
  const suggestions = hasUserMessages
    ? (lastAssistantMessage?.followUpSuggestions ?? []).map((suggestion) => suggestion.label)
    : starterPromptKeys.map((key) => t(key));
  const lastVisible = visibleMessages.at(-1);
  const replyHasText = Boolean(lastVisible?.role === "assistant" && lastVisible.content.trim());
  const showTyping = isTyping && !replyHasText;

  return (
    <section
      aria-busy={isTyping}
      aria-label={t("chat.label")}
      className={styles.chat}
    >
      <header className={styles.header}>
        <div className={styles.headerIdentity}>
          <AdeleAvatar size={36} />
          <div>
            <h1>{t("chat.meta")}</h1>
            <p className={styles.subtitle}>
              {away?.statusLabel
                ? vacationPresenceLine(away.statusLabel, knownPieceCount)
                : t("chat.knows", { count: knownPieceCount })}
            </p>
          </div>
        </div>
        <button className={styles.newButton} onClick={onNewConversation} type="button">
          {t("chat.new")}
        </button>
      </header>

      <div aria-live="polite" className={styles.messages} role="log">
        {visibleMessages.map((message, index) => (
          <ChatMessage
            continued={message.role === "assistant" && visibleMessages[index - 1]?.role === "assistant"}
            conversationId={conversation.backendId}
            key={message.id}
            message={message}
            onRefine={(prompt) => void onSendMessage(prompt)}
          />
        ))}

        {showTyping ? <TypingIndicator /> : null}
        <div ref={messagesEndRef} />
      </div>

      {error ? (
        <div className={styles.error} role="alert">
          {error}
        </div>
      ) : null}

      {suggestions.length > 0 ? (
        <div className={styles.suggestions} aria-label={t("chat.suggestions")}>
          {suggestions.map((suggestion) => (
            <SuggestionChip key={suggestion} onClick={(value) => void onSendMessage(value)}>
              {suggestion}
            </SuggestionChip>
          ))}
        </div>
      ) : null}

      <form aria-busy={isTyping} className={styles.composer} onSubmit={handleSubmit}>
        <button
          aria-label={t("chat.attach")}
          className={styles.attachButton}
          onClick={() => showToast(t("chat.attachSoon"))}
          type="button"
        >
          <Plus aria-hidden="true" size={18} />
        </button>
        <label className={styles.inputWrap}>
          <span className="srOnly">{t("chat.messageLabel")}</span>
          <textarea
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void submitDraft();
              }
            }}
            placeholder={t("chat.placeholder")}
            rows={1}
            value={draft}
          />
        </label>
        {isTyping ? (
          <button className={styles.sendButton} onClick={onStop} type="button">
            {t("chat.stop")}
          </button>
        ) : (
          <button className={styles.sendButton} disabled={!draft.trim()} type="submit">
            {t("chat.send")}
          </button>
        )}
      </form>

      <p className={styles.footnote}>
        {t("chat.footnote")} <Plus aria-hidden="true" size={12} /> {t("chat.footnotePhoto")}
      </p>
    </section>
  );
}
