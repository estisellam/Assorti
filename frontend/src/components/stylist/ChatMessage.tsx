import type { StylistMessage } from "../../types/stylist";
import { formatTime } from "../../utils/format";
import { AdeleAvatar } from "../common/AdeleAvatar";
import { OutfitRecommendationCard } from "./OutfitRecommendationCard";
import styles from "./ChatMessage.module.css";

interface ChatMessageProps {
  message: StylistMessage;
  conversationId: string | null;
  onRefine: (prompt: string) => void;
}

export function ChatMessage({ message, conversationId, onRefine }: ChatMessageProps) {
  const isAssistant = message.role === "assistant";

  if (!isAssistant) {
    return (
      <div className={styles.userRow}>
        <p className={styles.userBubble}>{message.content}</p>
      </div>
    );
  }

  return (
    <div>
      <div className={styles.assistantRow}>
        <AdeleAvatar className={styles.avatar} size={36} />
        <div className={styles.assistantBody}>
          <p className={styles.assistantMeta}>
            Adèle · <time dateTime={message.createdAt}>{formatTime(message.createdAt)}</time>
          </p>
          <p className={styles.assistantBubble}>{message.content}</p>
        </div>
      </div>

      {message.outfit ? (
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
