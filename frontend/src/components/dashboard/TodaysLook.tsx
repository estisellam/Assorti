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

  const occasion = formatOccasionLabel(outfit.occasion);

  return (
    <section aria-label="Today's look" className={styles.section}>
      <div className={styles.grid}>
        <div className={styles.garmentColumn}>
          <div className={styles.headingRow}>
            <h2>Today's look</h2>
            {occasion ? <p className={styles.occasion}>{occasion}</p> : null}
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
              <strong>Adèle</strong>
              <span>AI stylist</span>
            </div>
          </div>

          <p className={styles.quote}>
            &ldquo;
            {lookNote(outfit)}
            &rdquo;
          </p>

          <div className={styles.actions}>
            <button className={styles.primary} onClick={onWearToday} type="button">
              Wear today
            </button>
            <button className={styles.secondary} onClick={onAnotherIdea} type="button">
              Show another look
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
