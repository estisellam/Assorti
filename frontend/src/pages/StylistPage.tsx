import { ChatWindow } from "../components/stylist/ChatWindow";
import { ConversationHistory } from "../components/stylist/ConversationHistory";
import { RecommendationPanel } from "../components/stylist/RecommendationPanel";
import { WardrobeSummary } from "../components/stylist/WardrobeSummary";
import { useStylist } from "../hooks/useStylist";
import styles from "./StylistPage.module.css";

export function StylistPage() {
  const {
    activeConversation,
    conversations,
    deleteConversation,
    error,
    isLoading,
    isTyping,
    openConversation,
    renameConversation,
    sendMessage,
    startNewConversation,
    stopGenerating,
    wardrobe,
  } = useStylist();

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

        <RecommendationPanel
          isTyping={isTyping || isLoading}
          onGenerateAnother={() =>
            void sendMessage("Generate another suggestion from my wardrobe.")
          }
          recommendations={activeConversation.recommendations}
        />
      </aside>
    </div>
  );
}
