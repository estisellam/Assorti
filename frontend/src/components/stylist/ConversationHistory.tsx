import { Edit3, Trash2 } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

import type { StylistConversation } from "../../types/stylist";
import { formatShortDate } from "../../utils/format";
import styles from "./ConversationHistory.module.css";

interface ConversationHistoryProps {
  activeConversationId: string;
  conversations: StylistConversation[];
  onDelete: (conversationId: string) => void;
  onOpen: (conversationId: string) => void;
  onRename: (conversationId: string, title: string) => void;
}

export function ConversationHistory({
  activeConversationId,
  conversations,
  onDelete,
  onOpen,
  onRename,
}: ConversationHistoryProps) {
  const { t } = useTranslation();
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftTitle, setDraftTitle] = useState("");

  return (
    <section className={styles.history} aria-label={t("chat.history")}>
      <h2>{t("chat.conversations")}</h2>

      <div className={styles.list}>
        {conversations.map((conversation) => {
          const isActive = conversation.id === activeConversationId;
          const isEditing = editingId === conversation.id;

          return (
            <article
              className={[styles.item, isActive ? styles.itemActive : ""]
                .filter(Boolean)
                .join(" ")}
              key={conversation.id}
            >
              {isEditing ? (
                <form
                  className={styles.renameForm}
                  onSubmit={(event) => {
                    event.preventDefault();
                    onRename(conversation.id, draftTitle);
                    setEditingId(null);
                  }}
                >
                  <input
                    aria-label={t("chat.rename")}
                    autoFocus
                    onBlur={() => setEditingId(null)}
                    onKeyDown={(event) => {
                      if (event.key === "Escape") {
                        setEditingId(null);
                      }
                    }}
                    onChange={(event) => setDraftTitle(event.target.value)}
                    value={draftTitle}
                  />
                </form>
              ) : (
                <button
                  className={styles.openButton}
                  onClick={() => onOpen(conversation.id)}
                  type="button"
                >
                  <strong>{conversation.title}</strong>
                  <span>{formatShortDate(conversation.updatedAt)}</span>
                </button>
              )}

              <div className={styles.actions}>
                <button
                  aria-label={t("chat.renameNamed", { title: conversation.title })}
                  onClick={() => {
                    setEditingId(conversation.id);
                    setDraftTitle(conversation.title);
                  }}
                  type="button"
                >
                  <Edit3 aria-hidden="true" size={13} />
                </button>
                <button
                  aria-label={t("chat.deleteNamed", { title: conversation.title })}
                  onClick={() => onDelete(conversation.id)}
                  type="button"
                >
                  <Trash2 aria-hidden="true" size={13} />
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
