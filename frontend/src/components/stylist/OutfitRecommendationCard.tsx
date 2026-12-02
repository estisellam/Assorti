import { Check, Heart } from "lucide-react";
import { useState } from "react";

import { useToast } from "../../contexts/ToastContext";
import { getApiErrorMessage } from "../../services/http";
import { OutfitService } from "../../services/outfitService";
import type { GeneratedOutfitRecommendation } from "../../types/stylistResponse";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { GarmentFrame } from "../common/GarmentFrame";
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
  const { showToast } = useToast();

  const items = outfit.items ?? [];
  const pieceCount = items.length || outfit.item_ids.length;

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

  return (
    <article className={styles.card}>
      <div className={styles.header}>
        <h3>{outfit.name ?? outfit.occasion ?? "Suggested outfit"}</h3>
        <span className={styles.pieceCount}>{pieceCount} pieces from your wardrobe</span>
      </div>

      {outfit.reasoning_summary || outfit.stylist_notes ? (
        <p className={styles.reasoning}>{outfit.reasoning_summary ?? outfit.stylist_notes}</p>
      ) : null}

      {items.length > 0 ? (
        <div className={styles.items}>
          {items.map((item) => (
            <figure className={styles.item} key={item.id}>
              <GarmentFrame
                crop={item.image_crop}
                imageUrl={resolveMediaUrl(item.image_path ?? null)}
                name={item.name ?? "Item"}
                thumb
              />
              <figcaption>{item.name || "Item"}</figcaption>
            </figure>
          ))}
        </div>
      ) : null}

      <div className={styles.actions}>
        <button
          className={styles.saveButton}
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
          className={styles.textAction}
          onClick={() => showToast("Calendar is coming soon.")}
          type="button"
        >
          Add to calendar
        </button>
        <button
          className={styles.textAction}
          onClick={() => onRefine("Suggest a different piece for this look.")}
          type="button"
        >
          Swap a piece
        </button>
      </div>

      {saveError ? (
        <p className={styles.errorMessage} role="alert">
          {saveError}
        </p>
      ) : null}
    </article>
  );
}
