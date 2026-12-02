import { Check, Heart } from "lucide-react";
import { useState } from "react";
import { useTranslation } from "react-i18next";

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
  const { t } = useTranslation();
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
        <h3>{outfit.name ?? outfit.occasion ?? t("chat.suggested")}</h3>
        <span className={styles.pieceCount}>{t("counts.piecesFromWardrobe", { count: pieceCount })}</span>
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
                name={item.name ?? t("common.item")}
                thumb
              />
              <figcaption>{item.name || t("common.item")}</figcaption>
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
          {saveState === "saved" ? t("common.saved") : saveState === "saving" ? t("common.savingEllipsis") : t("chat.saveOutfit")}
        </button>
        <button
          className={styles.textAction}
          onClick={() => showToast(t("chat.calendarSoon"))}
          type="button"
        >
          {t("chat.addCalendar")}
        </button>
        <button
          className={styles.textAction}
          onClick={() => onRefine(t("chat.swapPrompt"))}
          type="button"
        >
          {t("chat.swap")}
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
