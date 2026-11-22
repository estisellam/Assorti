import { Sparkles } from "lucide-react";

import type { StylistMessage } from "../../types/stylist";
import { OutfitRecommendationCard } from "./OutfitRecommendationCard";
import styles from "./ChatMessage.module.css";

interface ChatMessageProps {
  message: StylistMessage;
  conversationId: string | null;
  onRefine: (prompt: string) => void;
}

export function ChatMessage({ message, conversationId, onRefine }: ChatMessageProps) {
  const isAssistant = message.role === "assistant";

  return (
    <div>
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

      {isAssistant && message.outfit ? (
        <div className={styles.outfitCardSlot}>
          <OutfitRecommendationCard
            conversationId={conversationId}
            onRefine={onRefine}
            outfit={message.outfit}
          />
        </div>
      ) : null}
    </div>
  );
}
