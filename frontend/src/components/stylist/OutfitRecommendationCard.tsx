import { Check, Heart, RefreshCw, ThumbsDown, ThumbsUp } from "lucide-react";
import { useState } from "react";

import { getApiErrorMessage } from "../../services/http";
import { OutfitService } from "../../services/outfitService";
import { RecommendationService, type RecommendationRating } from "../../services/recommendationService";
import type { GeneratedOutfitRecommendation } from "../../types/stylistResponse";
import { resolveMediaUrl } from "../../utils/imageUrl";
import styles from "./OutfitRecommendationCard.module.css";

interface OutfitRecommendationCardProps {
  outfit: GeneratedOutfitRecommendation;
  conversationId: string | null;
  onRefine: (prompt: string) => void;
}

type SaveState = "idle" | "saving" | "saved";

export function OutfitRecommendationCard({
  outfit,
  conversationId,
  onRefine,
}: OutfitRecommendationCardProps) {
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<RecommendationRating | null>(null);
  const [feedbackError, setFeedbackError] = useState<string | null>(null);

  const confidencePercent = Math.round(
    ((outfit.confidence ?? outfit.overall_score ?? 0.75) * 100),
  );
  const items = outfit.items ?? [];

  async function handleSave(): Promise<void> {
    if (saveState !== "idle") {
      return;
    }
    setSaveState("saving");
    setSaveError(null);
    try {
      await OutfitService.saveGeneratedOutfit(outfit, conversationId);
      setSaveState("saved");
    } catch (error) {
      setSaveState("idle");
      setSaveError(getApiErrorMessage(error));
    }
  }

  async function handleFeedback(rating: "up" | "down"): Promise<void> {
    const previous = feedback;
    setFeedback(rating);
    setFeedbackError(null);
    try {
      await RecommendationService.sendFeedback({
        rating,
        conversationId,
        itemIds: outfit.item_ids,
      });
    } catch (error) {
      setFeedback(previous);
      setFeedbackError(getApiErrorMessage(error));
    }
  }

  return (
    <article className={styles.card}>
      <div className={styles.header}>
        <div>
          <span>{outfit.occasion ?? outfit.style_label ?? "Suggested look"}</span>
          <h3>{outfit.name ?? "Suggested outfit"}</h3>
        </div>
        <div className={styles.confidence}>
          <strong>{confidencePercent}%</strong>
          <span>Match</span>
        </div>
      </div>

      {outfit.reasoning_summary || outfit.stylist_notes ? (
        <p className={styles.reasoning}>{outfit.reasoning_summary ?? outfit.stylist_notes}</p>
      ) : null}

      {items.length > 0 ? (
        <div className={styles.items}>
          {items.map((item) => {
            const imageUrl = resolveMediaUrl(item.image_path ?? null);
            return (
              <div className={styles.item} key={item.id}>
                {imageUrl ? (
                  <img alt={item.name ?? ""} className={styles.itemImage} src={imageUrl} />
                ) : (
                  <div className={styles.itemImageFallback} aria-hidden="true" />
                )}
                <span>{item.name || "Item"}</span>
              </div>
            );
          })}
        </div>
      ) : (
        <div className={styles.meta}>
          <span>{outfit.item_ids.length} pieces</span>
        </div>
      )}

      <div className={styles.actions}>
        <button
          disabled={saveState !== "idle"}
          onClick={() => void handleSave()}
          type="button"
        >
          {saveState === "saved" ? (
            <Check aria-hidden="true" size={15} />
          ) : (
            <Heart aria-hidden="true" size={15} />
          )}
          {saveState === "saved" ? "Saved" : saveState === "saving" ? "Saving..." : "Save outfit"}
        </button>
        <button
          aria-pressed={feedback === "up"}
          className={feedback === "up" ? styles.feedbackActive : undefined}
          onClick={() => void handleFeedback("up")}
          type="button"
        >
          <ThumbsUp aria-hidden="true" size={15} />
          Like
        </button>
        <button
          aria-pressed={feedback === "down"}
          className={feedback === "down" ? styles.feedbackActive : undefined}
          onClick={() => void handleFeedback("down")}
          type="button"
        >
          <ThumbsDown aria-hidden="true" size={15} />
          Not for me
        </button>
        <button onClick={() => onRefine("Suggest another outfit for me.")} type="button">
          <RefreshCw aria-hidden="true" size={15} />
          Suggest another
        </button>
      </div>

      {saveError ? (
        <p className={styles.errorMessage} role="alert">
          {saveError}
        </p>
      ) : null}
      {feedbackError ? (
        <p className={styles.errorMessage} role="alert">
          {feedbackError}
        </p>
      ) : null}
    </article>
  );
}
