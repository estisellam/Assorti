import { useNavigate } from "react-router-dom";

import { routes } from "../../routes/paths";
import styles from "./AddAPieceCard.module.css";

interface AddAPieceCardProps {
  reviewCount: number;
}

export function AddAPieceCard({ reviewCount }: AddAPieceCardProps) {
  const navigate = useNavigate();

  return (
    <div aria-label="Add a piece" className={styles.section}>
      <h2>Add a piece</h2>
      <p className={styles.hint}>Photograph a garment and we&apos;ll fill in the details. Your photos stay private.</p>

      <div className={styles.actions}>
        <button
          className={styles.primaryAction}
          onClick={() => navigate(routes.wardrobe + "/new")}
          type="button"
        >
          Upload a photo
        </button>
        <button
          className={styles.secondaryAction}
          onClick={() => navigate(`${routes.wardrobe}?batch=1`)}
          type="button"
        >
          Add several items
        </button>
        <button
          className={styles.secondaryAction}
          onClick={() => navigate(routes.wardrobe + "/new")}
          type="button"
        >
          Add without a photo
        </button>
      </div>

      {reviewCount > 0 ? (
        <p className={styles.reviewLine}>
          {reviewCount === 1 ? "1 piece is" : `${reviewCount} pieces are`} waiting for your review
          {" · "}
          <button className={styles.reviewLink} onClick={() => navigate(routes.wardrobe)} type="button">
            Review
          </button>
        </p>
      ) : null}
    </div>
  );
}
