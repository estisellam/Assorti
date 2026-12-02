import { useEffect, useRef } from "react";
import { useTranslation } from "react-i18next";
import { useLocation, useNavigate } from "react-router-dom";

import { ChatWindow } from "../components/stylist/ChatWindow";
import { ConversationHistory } from "../components/stylist/ConversationHistory";
import { useStylist } from "../hooks/useStylist";
import styles from "./StylistPage.module.css";

export function StylistPage() {
  const {
    activeConversation,
    conversations,
    deleteConversation,
    error,
    isTyping,
    openConversation,
    renameConversation,
    sendMessage,
    startNewConversation,
    stopGenerating,
    wardrobe,
  } = useStylist();

  const { t } = useTranslation();
  const location = useLocation();
  const navigate = useNavigate();
  const hasSentPrefill = useRef(false);

  useEffect(() => {
    const state = location.state as { prefill?: string } | null;
    const prefill = state?.prefill;

    if (prefill && !hasSentPrefill.current) {
      hasSentPrefill.current = true;
      void sendMessage(prefill);
      navigate(location.pathname, { replace: true, state: null });
    }
  }, [location.state, location.pathname, navigate, sendMessage]);

  return (
    <div className={styles.page}>
      <div className={styles.leftColumn}>
        <ChatWindow
          conversation={activeConversation}
          error={error}
          isTyping={isTyping}
          knownPieceCount={wardrobe.clothingItems.length}
          onNewConversation={startNewConversation}
          onSendMessage={sendMessage}
          onStop={stopGenerating}
        />
      </div>

      <aside className={styles.rightColumn}>
        <figure className={styles.portrait}>
          <img alt="" src="/brand/adele-full.jpg" />
          <figcaption>{t("chat.portrait")}</figcaption>
        </figure>

        <ConversationHistory
          activeConversationId={activeConversation.id}
          conversations={conversations}
          onDelete={deleteConversation}
          onOpen={openConversation}
          onRename={renameConversation}
        />
      </aside>
    </div>
  );
}
