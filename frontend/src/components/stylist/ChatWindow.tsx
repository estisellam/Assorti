import { ArrowUp, Plus, Square } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import type { StylistConversation } from "../../types/stylist";
import { AdeleAvatar } from "../common/AdeleAvatar";
import { ChatMessage } from "./ChatMessage";
import { EmptyConversation } from "./EmptyConversation";
import { TypingIndicator } from "./TypingIndicator";
import styles from "./ChatWindow.module.css";

interface ChatWindowProps {
  conversation: StylistConversation;
  error: string | null;
  isTyping: boolean;
  onNewConversation: () => void;
  onSendMessage: (message: string) => Promise<void>;
  onStop: () => void;
}

export function ChatWindow({
  conversation,
  error,
  isTyping,
  onNewConversation,
  onSendMessage,
  onStop,
}: ChatWindowProps) {
  const [draft, setDraft] = useState("");
  const messagesEndRef = useRef<HTMLDivElement | null>(null);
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

  return (
    <section
      aria-busy={isTyping}
      aria-label="Stylist conversation"
      className={styles.chat}
    >
      <header className={styles.header}>
        <div className={styles.headerIdentity}>
          <AdeleAvatar size={40} />
          <div>
            <span className={styles.kicker}>Adèle · AI stylist</span>
            <h1>{conversation.title}</h1>
          </div>
        </div>
        <button className={styles.newButton} onClick={onNewConversation} type="button">
          <Plus aria-hidden="true" size={17} />
          New Session
        </button>
      </header>

      <div className={styles.messages}>
        {hasUserMessages ? (
          conversation.messages.map((message) => (
            <ChatMessage
              conversationId={conversation.backendId}
              key={message.id}
              message={message}
              onRefine={(prompt) => void onSendMessage(prompt)}
            />
          ))
        ) : (
          <EmptyConversation onPrompt={onSendMessage} />
        )}

        {isTyping ? (
          <div className={styles.typingRow}>
            <TypingIndicator />
          </div>
        ) : null}
        <div ref={messagesEndRef} />
      </div>

      {error ? (
        <div className={styles.error} role="alert">
          {error}
        </div>
      ) : null}

      <form aria-busy={isTyping} className={styles.composer} onSubmit={handleSubmit}>
        <label className={styles.inputWrap}>
          <span className="srOnly">Message your stylist</span>
          <textarea
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter" && !event.shiftKey) {
                event.preventDefault();
                void submitDraft();
              }
            }}
            placeholder="Tell your stylist where you are going..."
            rows={1}
            value={draft}
          />
        </label>
        {isTyping ? (
          <button
            aria-label="Stop generating"
            className={styles.sendButton}
            onClick={onStop}
            type="button"
          >
            <Square aria-hidden="true" size={16} />
          </button>
        ) : (
          <button
            aria-label="Send message"
            className={styles.sendButton}
            disabled={!draft.trim()}
            type="submit"
          >
            <ArrowUp aria-hidden="true" size={18} />
          </button>
        )}
      </form>
    </section>
  );
}
