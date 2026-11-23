import { ArrowRight } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { routes } from "../../routes/paths";
import styles from "./PiecesToReviewCard.module.css";

interface PiecesToReviewCardProps {
  count: number;
}

export function PiecesToReviewCard({ count }: PiecesToReviewCardProps) {
  const navigate = useNavigate();

  if (count === 0) {
    return null;
  }

  return (
    <button
      className={styles.card}
      onClick={() => navigate(routes.wardrobe)}
      type="button"
    >
      <span className={styles.count}>{count}</span>
      <span className={styles.copy}>
        <strong>{count === 1 ? "1 piece to review" : `${count} pieces to review`}</strong>
        <span>Check the details we suggested</span>
      </span>
      <ArrowRight aria-hidden="true" size={18} />
    </button>
  );
}
