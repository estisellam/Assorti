import type { Outfit } from "../../types/outfit";
import { OutfitCard } from "./OutfitCard";
import styles from "./OutfitsGrid.module.css";

interface OutfitsGridProps {
  outfits: Outfit[];
  onDelete: (outfit: Outfit) => void;
  onDuplicate: (outfit: Outfit) => void;
  onEdit: (outfit: Outfit) => void;
}

export function OutfitsGrid({
  outfits,
  onDelete,
  onDuplicate,
  onEdit,
}: OutfitsGridProps) {
  return (
    <section className={styles.grid} aria-label="Outfits">
      {outfits.map((outfit) => (
        <OutfitCard
          key={outfit.id}
          onDelete={() => onDelete(outfit)}
          onDuplicate={() => onDuplicate(outfit)}
          onEdit={() => onEdit(outfit)}
          outfit={outfit}
        />
      ))}
    </section>
  );
}
