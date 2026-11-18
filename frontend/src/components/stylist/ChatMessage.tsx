import { Sparkles } from "lucide-react";

import type { StylistMessage } from "../../services/aiService";
import styles from "./ChatMessage.module.css";

interface ChatMessageProps {
  message: StylistMessage;
}

export function ChatMessage({ message }: ChatMessageProps) {
  const isAssistant = message.role === "assistant";

  return (
    <article
      className={[styles.message, isAssistant ? styles.assistant : styles.user]
        .filter(Boolean)
        .join(" ")}
    >
      {isAssistant ? (
        <span className={styles.avatar}>
          <Sparkles aria-hidden="true" size={16} />
        </span>
      ) : null}
      <div className={styles.bubble}>
        <p>{message.content}</p>
      </div>
    </article>
  );
}
