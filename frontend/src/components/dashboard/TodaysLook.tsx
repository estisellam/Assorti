import { Check, Shuffle } from "lucide-react";

import type { Outfit } from "../../types/outfit";
import { AdeleAvatar } from "../common/AdeleAvatar";
import { GarmentFrame } from "../common/GarmentFrame";
import { resolveMediaUrl } from "../../utils/imageUrl";
import styles from "./TodaysLook.module.css";

interface TodaysLookProps {
  outfit: Outfit | null;
  lookIndex: number;
  lookCount: number;
  onWearToday: () => void;
  onAnotherIdea: () => void;
}

export function TodaysLook({
  outfit,
  lookIndex,
  lookCount,
  onWearToday,
  onAnotherIdea,
}: TodaysLookProps) {
  if (!outfit) {
    return (
      <section className={styles.card} aria-label="Today's look">
        <span className={styles.eyebrow}>le look du jour</span>
        <h2>No look planned yet</h2>
        <p className={styles.empty}>
          Save an outfit or ask Adèle to put one together, and it will appear here.
        </p>
      </section>
    );
  }

  return (
    <section className={styles.card} aria-label="Today's look">
      <div className={styles.headingRow}>
        <div>
          <span className={styles.eyebrow}>le look du jour · n° {lookIndex + 1}</span>
          <h2>Today's look</h2>
        </div>
      </div>

      <div className={styles.items}>
        {outfit.clothing_items.map((item) => (
          <figure className={styles.item} key={item.id}>
            <GarmentFrame imageUrl={resolveMediaUrl(item.image_path)} name={item.name} />
            <figcaption>{item.name}</figcaption>
          </figure>
        ))}
      </div>

      <div className={styles.adeleNote}>
        <AdeleAvatar size={44} />
        <div>
          <span className={styles.adeleEyebrow}>Adèle</span>
          <p>
            {outfit.description ||
              `${outfit.name} pairs easily and keeps you comfortable for the day ahead.`}
          </p>
        </div>
      </div>

      <div className={styles.actions}>
        <button className={styles.primary} onClick={onWearToday} type="button">
          <Check aria-hidden="true" size={16} />
          Wear today
        </button>
        {lookCount > 1 ? (
          <button className={styles.secondary} onClick={onAnotherIdea} type="button">
            <Shuffle aria-hidden="true" size={16} />
            Another idea
          </button>
        ) : null}
      </div>
    </section>
  );
}
