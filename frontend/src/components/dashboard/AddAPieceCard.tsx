import { Camera } from "lucide-react";
import { useNavigate } from "react-router-dom";

import { routes } from "../../routes/paths";
import styles from "./AddAPieceCard.module.css";

export function AddAPieceCard() {
  const navigate = useNavigate();

  return (
    <section className={styles.card} aria-label="Add a piece">
      <h2>Add a piece</h2>

      <button
        className={styles.photoButton}
        onClick={() => navigate(routes.wardrobe + "/new")}
        type="button"
      >
        <span className={styles.iconWrap}>
          <Camera aria-hidden="true" size={20} />
        </span>
        <span>
          <strong>Add from a photo</strong>
          <span className={styles.hint}>We'll fill in the details for you</span>
          <span className={styles.privacy}>Your photos stay private</span>
        </span>
      </button>

      <button
        className={styles.manualLink}
        onClick={() => navigate(routes.wardrobe + "/new")}
        type="button"
      >
        Add without a photo
      </button>
    </section>
  );
}
