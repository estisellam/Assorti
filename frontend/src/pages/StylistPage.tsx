import { useEffect, useRef } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { ChatWindow } from "../components/stylist/ChatWindow";
import { ConversationHistory } from "../components/stylist/ConversationHistory";
import { WardrobeSummary } from "../components/stylist/WardrobeSummary";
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
          onNewConversation={startNewConversation}
          onSendMessage={sendMessage}
          onStop={stopGenerating}
        />
      </div>

      <aside className={styles.rightColumn}>
        <ConversationHistory
          activeConversationId={activeConversation.id}
          conversations={conversations}
          onDelete={deleteConversation}
          onNew={startNewConversation}
          onOpen={openConversation}
          onRename={renameConversation}
        />

        <WardrobeSummary
          categories={wardrobe.categories}
          clothingItems={wardrobe.clothingItems}
        />
      </aside>
    </div>
  );
}
