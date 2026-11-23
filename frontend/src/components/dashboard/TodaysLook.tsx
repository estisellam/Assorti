import { Shuffle } from "lucide-react";

import type { Outfit } from "../../types/outfit";
import { AdeleAvatar } from "../common/AdeleAvatar";
import { GarmentFrame } from "../common/GarmentFrame";
import { resolveMediaUrl } from "../../utils/imageUrl";
import styles from "./TodaysLook.module.css";

interface TodaysLookProps {
  outfit: Outfit | null;
  lookCount: number;
  onWearToday: () => void;
  onAnotherIdea: () => void;
}

export function TodaysLook({ outfit, lookCount, onWearToday, onAnotherIdea }: TodaysLookProps) {
  if (!outfit) {
    return (
      <section aria-label="Today's look" className={styles.section}>
        <h2>No look planned yet</h2>
        <p className={styles.empty}>
          Save an outfit or ask Adèle to put one together, and it will appear here.
        </p>
      </section>
    );
  }

  return (
    <section aria-label="Today's look" className={styles.section}>
      <div className={styles.grid}>
        <div className={styles.garmentColumn}>
          <div className={styles.headingRow}>
            <h2>Today's look</h2>
            {outfit.occasion ? <p className={styles.occasion}>{outfit.occasion}</p> : null}
          </div>

          <div className={styles.items}>
            {outfit.clothing_items.map((item) => (
              <figure className={styles.item} key={item.id}>
                <GarmentFrame imageUrl={resolveMediaUrl(item.image_path)} name={item.name} />
                <figcaption>{item.name}</figcaption>
              </figure>
            ))}
          </div>
        </div>

        <div className={styles.adeleColumn}>
          <div className={styles.adeleHeader}>
            <AdeleAvatar size={40} />
            <div>
              <strong>Adèle</strong>
              <span>AI stylist</span>
            </div>
          </div>

          <p className={styles.quote}>
            &ldquo;
            {outfit.description ||
              `${outfit.name} pairs easily and keeps you comfortable for the day ahead.`}
            &rdquo;
          </p>

          <div className={styles.actions}>
            <button className={styles.primary} onClick={onWearToday} type="button">
              Wear today
            </button>
            {lookCount > 1 ? (
              <button className={styles.secondary} onClick={onAnotherIdea} type="button">
                <Shuffle aria-hidden="true" size={14} />
                Show another look
              </button>
            ) : null}
          </div>
        </div>
      </div>
    </section>
  );
}
