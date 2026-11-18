import type { StylistRecommendation } from "../../services/aiService";
import { RecommendationCard } from "./RecommendationCard";
import { TypingIndicator } from "./TypingIndicator";
import styles from "./RecommendationPanel.module.css";

interface RecommendationPanelProps {
  isTyping: boolean;
  onGenerateAnother: () => void;
  recommendations: StylistRecommendation[];
}

export function RecommendationPanel({
  isTyping,
  onGenerateAnother,
  recommendations,
}: RecommendationPanelProps) {
  return (
    <section className={styles.panel} aria-label="Stylist recommendations">
      <div className={styles.header}>
        <span>Recommendations</span>
        <h2>Current edit</h2>
      </div>

      {isTyping ? (
        <div className={styles.skeletonStack}>
          <div className={styles.skeletonCard} />
          <TypingIndicator />
        </div>
      ) : null}

      {!isTyping && recommendations.length === 0 ? (
        <div className={styles.empty}>
          <span />
          <p>Recommendations will appear here as your stylist shapes the look.</p>
        </div>
      ) : null}

      {!isTyping
        ? recommendations.map((recommendation) => (
            <RecommendationCard
              key={recommendation.id}
              onGenerateAnother={onGenerateAnother}
              recommendation={recommendation}
            />
          ))
        : null}
    </section>
  );
}
