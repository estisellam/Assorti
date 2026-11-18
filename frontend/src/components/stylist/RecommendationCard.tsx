import { ExternalLink, RefreshCw, Save } from "lucide-react";
import { useState } from "react";

import type { StylistRecommendation } from "../../services/aiService";
import styles from "./RecommendationCard.module.css";

interface RecommendationCardProps {
  recommendation: StylistRecommendation;
  onGenerateAnother: () => void;
}

export function RecommendationCard({
  recommendation,
  onGenerateAnother,
}: RecommendationCardProps) {
  const [actionMessage, setActionMessage] = useState("");

  return (
    <article className={styles.card}>
      <div className={styles.header}>
        <div>
          <span>{recommendation.occasion}</span>
          <h3>{recommendation.title}</h3>
        </div>
        <div className={styles.confidence}>
          <strong>{recommendation.confidence}%</strong>
          <span>Confidence</span>
        </div>
      </div>

      <div className={styles.meta}>
        <span>{recommendation.season}</span>
        <span>{recommendation.items.length} pieces</span>
      </div>

      <p className={styles.reasoning}>{recommendation.reasoning}</p>

      <div className={styles.items}>
        {recommendation.items.map((item) => (
          <span className={styles.item} key={item.id}>
            {item.name}
          </span>
        ))}
      </div>

      <div className={styles.actions}>
        <button
          onClick={() =>
            setActionMessage("Save outfit will connect when styling endpoints are available.")
          }
          type="button"
        >
          <Save aria-hidden="true" size={15} />
          Save outfit
        </button>
        <button
          onClick={() =>
            setActionMessage("Open outfit will be available after the look is saved.")
          }
          type="button"
        >
          <ExternalLink aria-hidden="true" size={15} />
          Open outfit
        </button>
        <button onClick={onGenerateAnother} type="button">
          <RefreshCw aria-hidden="true" size={15} />
          Generate another
        </button>
      </div>

      {actionMessage ? (
        <p className={styles.actionMessage} role="status">
          {actionMessage}
        </p>
      ) : null}
    </article>
  );
}
