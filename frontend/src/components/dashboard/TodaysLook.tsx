import { useTranslation } from "react-i18next";

import { translateLabel } from "../../i18n/labels";
import type { Outfit } from "../../types/outfit";
import { formatOccasionLabel } from "../../utils/format";
import { resolveMediaUrl } from "../../utils/imageUrl";
import { AdeleAvatar } from "../common/AdeleAvatar";
import { GarmentFrame } from "../common/GarmentFrame";
import { lookNote } from "./lookNote";
import styles from "./TodaysLook.module.css";

interface TodaysLookProps {
  outfit: Outfit | null;
  onWearToday: () => void;
  onAnotherIdea: () => void;
}

export function TodaysLook({ outfit, onWearToday, onAnotherIdea }: TodaysLookProps) {
  const { t } = useTranslation();

  if (!outfit) {
    return (
      <section aria-label={t("home.todaysLook")} className={styles.section}>
        <h2>{t("home.todayEmptyTitle")}</h2>
        <p className={styles.empty}>{t("home.todayEmpty")}</p>
      </section>
    );
  }

  const occasion = formatOccasionLabel(outfit.occasion);

  return (
    <section aria-label={t("home.todaysLook")} className={styles.section}>
      <div className={styles.grid}>
        <div className={styles.garmentColumn}>
          <div className={styles.headingRow}>
            <h2>{t("home.todaysLook")}</h2>
            {occasion ? <p className={styles.occasion}>{translateLabel(occasion)}</p> : null}
          </div>

          <div className={styles.items}>
            {outfit.clothing_items.map((item) => (
              <figure className={styles.item} key={item.id}>
                <GarmentFrame
                  crop={item.image_crop}
                  imageUrl={resolveMediaUrl(item.image_path)}
                  name={item.name}
                />
                <figcaption>{item.name}</figcaption>
              </figure>
            ))}
          </div>
        </div>

        <div className={styles.adeleColumn}>
          <div className={styles.adeleHeader}>
            <AdeleAvatar size={40} />
            <div>
              <strong>{t("chat.meta")}</strong>
              <span>{t("home.aiStylist")}</span>
            </div>
          </div>

          <p className={styles.quote}>
            &ldquo;
            {lookNote(outfit)}
            &rdquo;
          </p>

          <div className={styles.actions}>
            <button className={styles.primary} onClick={onWearToday} type="button">
              {t("home.wearToday")}
            </button>
            <button className={styles.secondary} onClick={onAnotherIdea} type="button">
              {t("home.another")}
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
