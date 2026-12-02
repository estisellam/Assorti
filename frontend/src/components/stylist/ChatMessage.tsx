import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";

import type { StylistMessage } from "../../types/stylist";
import { formatTime } from "../../utils/format";
import { AdeleAvatar } from "../common/AdeleAvatar";
import { OutfitRecommendationCard } from "./OutfitRecommendationCard";
import styles from "./ChatMessage.module.css";

interface ChatMessageProps {
  message: StylistMessage;
  conversationId: string | null;
  continued?: boolean;
  onRefine: (prompt: string) => void;
}

export function ChatMessage({ message, conversationId, continued = false, onRefine }: ChatMessageProps) {
  const { t } = useTranslation();
  const isAssistant = message.role === "assistant";

  if (!isAssistant) {
    return (
      <div className={styles.userRow}>
        <p className={styles.userBubble} dir="auto">{message.content}</p>
      </div>
    );
  }

  return (
    <div>
      <div className={continued ? styles.assistantRowContinued : styles.assistantRow}>
        {continued ? (
          <span aria-hidden="true" className={styles.avatarSpacer} />
        ) : (
          <AdeleAvatar className={styles.avatar} size={36} />
        )}
        <div className={styles.assistantBody}>
          {continued ? null : (
            <p className={styles.assistantMeta}>
              {t("chat.meta")} · <time dateTime={message.createdAt}>{formatTime(message.createdAt)}</time>
            </p>
          )}
          {message.imageSrc ? (
            <figure className={styles.photo}>
              <img alt={message.imageAlt ?? ""} src={message.imageSrc} />
            </figure>
          ) : null}
          {message.content || message.link ? (
            <div className={message.imageSrc ? styles.assistantBubbleAfterPhoto : styles.assistantBubble} dir="auto">
              {message.content ? <p>{message.content}</p> : null}
              {message.link ? (
                <Link className={styles.contactLink} to={message.link.href}>
                  {message.link.label}
                </Link>
              ) : null}
            </div>
          ) : null}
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
