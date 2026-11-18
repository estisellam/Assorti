import { Edit3, Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import type { StylistConversation } from "../../services/aiService";
import { formatShortDate } from "../../utils/format";
import styles from "./ConversationHistory.module.css";

interface ConversationHistoryProps {
  activeConversationId: string;
  conversations: StylistConversation[];
  onDelete: (conversationId: string) => void;
  onNew: () => void;
  onOpen: (conversationId: string) => void;
  onRename: (conversationId: string, title: string) => void;
}

export function ConversationHistory({
  activeConversationId,
  conversations,
  onDelete,
  onNew,
  onOpen,
  onRename,
}: ConversationHistoryProps) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draftTitle, setDraftTitle] = useState("");

  return (
    <section className={styles.history} aria-label="Conversation history">
      <div className={styles.header}>
        <div>
          <span>History</span>
          <h2>Styling sessions</h2>
        </div>
        <button aria-label="Start new session" onClick={onNew} type="button">
          <Plus aria-hidden="true" size={16} />
        </button>
      </div>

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
                    aria-label="Rename conversation"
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
                  aria-label={`Rename ${conversation.title}`}
                  onClick={() => {
                    setEditingId(conversation.id);
                    setDraftTitle(conversation.title);
                  }}
                  type="button"
                >
                  <Edit3 aria-hidden="true" size={14} />
                </button>
                <button
                  aria-label={`Delete ${conversation.title}`}
                  onClick={() => onDelete(conversation.id)}
                  type="button"
                >
                  <Trash2 aria-hidden="true" size={14} />
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
