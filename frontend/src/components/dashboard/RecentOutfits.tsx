import { Heart, Sparkles } from "lucide-react";
import { KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";

import { Card } from "../common/Card";
import { SectionHeader } from "./SectionHeader";
import { routes } from "../../routes/paths";
import type { Outfit } from "../../types/outfit";
import { formatShortDate } from "../../utils/format";
import { resolveMediaUrl } from "../../utils/imageUrl";
import styles from "./RecentOutfits.module.css";

interface RecentOutfitsProps {
  outfits: Outfit[];
}

export function RecentOutfits({ outfits }: RecentOutfitsProps) {
  const navigate = useNavigate();
  const openOutfits = () => navigate(routes.outfits);
  const openOutfit = (outfitId: string) => navigate(`${routes.outfits}/${outfitId}`);

  function handleCardKeyDown(
    event: KeyboardEvent<HTMLDivElement>,
    outfitId: string,
  ): void {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      openOutfit(outfitId);
    }
  }

  return (
    <section aria-labelledby="recent-outfits-heading">
      <SectionHeader actionLabel="View all" onAction={openOutfits} title="Recent outfits" />
      {outfits.length > 0 ? (
        <div className={styles.grid}>
          {outfits.map((outfit) => (
            <Card
              aria-label={`Open outfit ${outfit.name}`}
              className={styles.card}
              key={outfit.id}
              onClick={() => openOutfit(outfit.id)}
              onKeyDown={(event) => handleCardKeyDown(event, outfit.id)}
              role="button"
              tabIndex={0}
            >
              <OutfitMedia outfit={outfit} />
              <div className={styles.body}>
                <div>
                  <p className={styles.name}>{outfit.name}</p>
                  <p className={styles.date}>{formatShortDate(outfit.created_at)}</p>
                </div>
                <button
                  aria-label={outfit.is_favorite ? "Favorite outfit" : "Not favorite"}
                  className={styles.favorite}
                  onClick={(event) => {
                    event.stopPropagation();
                    openOutfit(outfit.id);
                  }}
                  type="button"
                >
                  <Heart
                    aria-hidden="true"
                    fill={outfit.is_favorite ? "currentColor" : "none"}
                    size={22}
                  />
                </button>
              </div>
            </Card>
          ))}
        </div>
      ) : (
        <p className={styles.empty}>No outfits yet.</p>
      )}
    </section>
  );
}

function OutfitMedia({ outfit }: { outfit: Outfit }) {
  const outfitImage = resolveMediaUrl(outfit.image_path);
  const itemImages = outfit.clothing_items
    .map((item) => resolveMediaUrl(item.image_path))
    .filter((image): image is string => Boolean(image))
    .slice(0, 4);

  if (outfitImage) {
    return (
      <div className={styles.media}>
        <img alt="" src={outfitImage} />
      </div>
    );
  }

  if (itemImages.length > 0) {
    return (
      <div className={styles.media}>
        <div className={styles.itemsPreview}>
          {itemImages.map((image) => (
            <img alt="" key={image} src={image} />
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className={styles.media}>
      <Sparkles aria-hidden="true" className={styles.fallbackIcon} size={42} />
    </div>
  );
}
