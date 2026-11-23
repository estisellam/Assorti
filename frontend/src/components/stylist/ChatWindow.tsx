import { Plus } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import type { StylistConversation } from "../../types/stylist";
import { AdeleAvatar } from "../common/AdeleAvatar";
import { useToast } from "../../contexts/ToastContext";
import { ChatMessage } from "./ChatMessage";
import { SuggestionChip } from "./SuggestionChip";
import { TypingIndicator } from "./TypingIndicator";
import styles from "./ChatWindow.module.css";

const starterPrompts = [
  "What should I wear today?",
  "I have a business meeting.",
  "I need a summer outfit.",
  "Suggest something elegant.",
];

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

  const lastAssistantMessage = [...conversation.messages]
    .reverse()
    .find((message) => message.role === "assistant");
  const suggestions = hasUserMessages
    ? (lastAssistantMessage?.followUpSuggestions ?? []).map((suggestion) => suggestion.label)
    : starterPrompts;

  return (
    <section
      aria-busy={isTyping}
      aria-label="Stylist conversation"
      className={styles.chat}
    >
      <header className={styles.header}>
        <div className={styles.headerIdentity}>
          <AdeleAvatar size={36} />
          <div>
            <h1>Adèle</h1>
            <p className={styles.subtitle}>AI stylist · knows your {knownPieceCount} pieces</p>
          </div>
        </div>
        <button className={styles.newButton} onClick={onNewConversation} type="button">
          New chat
        </button>
      </header>

      <div aria-live="polite" className={styles.messages} role="log">
        {conversation.messages.map((message) => (
          <ChatMessage
            conversationId={conversation.backendId}
            key={message.id}
            message={message}
            onRefine={(prompt) => void onSendMessage(prompt)}
          />
        ))}

        {isTyping ? <TypingIndicator /> : null}
        <div ref={messagesEndRef} />
      </div>

      {error ? (
        <div className={styles.error} role="alert">
          {error}
        </div>
      ) : null}

      {suggestions.length > 0 ? (
        <div className={styles.suggestions} aria-label="Suggested replies">
          {suggestions.map((suggestion) => (
            <SuggestionChip key={suggestion} onClick={(value) => void onSendMessage(value)}>
              {suggestion}
            </SuggestionChip>
          ))}
        </div>
      ) : null}

      <form aria-busy={isTyping} className={styles.composer} onSubmit={handleSubmit}>
        <button
          aria-label="Add a photo of a piece"
          className={styles.attachButton}
          onClick={() => showToast("Attaching photos in chat is coming soon.")}
          type="button"
        >
          <Plus aria-hidden="true" size={18} />
        </button>
        <label className={styles.inputWrap}>
          <span className="srOnly">Message Adèle</span>
          <textarea
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void submitDraft();
              }
            }}
            placeholder="Message Adèle..."
            rows={1}
            value={draft}
          />
        </label>
        {isTyping ? (
          <button className={styles.sendButton} onClick={onStop} type="button">
            Stop
          </button>
        ) : (
          <button className={styles.sendButton} disabled={!draft.trim()} type="submit">
            Send
          </button>
        )}
      </form>

      <p className={styles.footnote}>
        Adèle is an AI and can make mistakes. <Plus aria-hidden="true" size={12} /> adds a photo of a piece.
      </p>
    </section>
  );
}
