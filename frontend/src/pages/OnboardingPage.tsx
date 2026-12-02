import { useNavigate } from "react-router-dom";

import { Button } from "../components/common/Button";
import { routes } from "../routes/paths";
import styles from "./OnboardingPage.module.css";

export function OnboardingPage() {
  const navigate = useNavigate();

  return (
    <div className={styles.page}>
      <div className={styles.copy}>
        <h1>Add your first piece</h1>
        <p className={styles.lede}>
          Photograph what you own. Once a few pieces are saved, Adèle can suggest outfits.
        </p>

        <ol className={styles.steps}>
          <li>Photograph one piece, or several laid out together.</li>
          <li>Review the details we suggest.</li>
          <li>Save them to your wardrobe.</li>
        </ol>

        <p className={styles.note}>
          Lay the clothes on a plain surface in a colour different from the clothes. Keep them
          from overlapping, and use good light.
        </p>
        <p className={styles.note}>Your photos stay on your account.</p>

        <div className={styles.actions}>
          <Button onClick={() => navigate(`${routes.wardrobe}?batch=1`)} type="button">
            Add several items
          </Button>
          <Button
            onClick={() => navigate(`${routes.wardrobe}/new`)}
            type="button"
            variant="secondary"
          >
            Add a piece
          </Button>
        </div>
      </div>

      <figure className={styles.portrait}>
        <img alt="Adèle, your AI stylist" src="/brand/adle in the city.png" />
        <figcaption>Adèle · AI stylist</figcaption>
      </figure>
    </div>
  );
}
