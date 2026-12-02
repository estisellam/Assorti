import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { routes } from "../../routes/paths";
import styles from "./AddAPieceCard.module.css";

interface AddAPieceCardProps {
  reviewCount: number;
}

export function AddAPieceCard({ reviewCount }: AddAPieceCardProps) {
  const navigate = useNavigate();
  const { t } = useTranslation();

  return (
    <div aria-label={t("home.addPiece")} className={styles.section}>
      <h2>{t("home.addPiece")}</h2>
      <p className={styles.hint}>{t("home.addHint")}</p>

      <div className={styles.actions}>
        <button
          className={styles.primaryAction}
          onClick={() => navigate(routes.wardrobe + "/new")}
          type="button"
        >
          {t("home.upload")}
        </button>
        <button
          className={styles.secondaryAction}
          onClick={() => navigate(`${routes.wardrobe}?batch=1`)}
          type="button"
        >
          {t("onboarding.several")}
        </button>
        <button
          className={styles.secondaryAction}
          onClick={() => navigate(routes.wardrobe + "/new")}
          type="button"
        >
          {t("home.withoutPhoto")}
        </button>
      </div>

      {reviewCount > 0 ? (
        <p className={styles.reviewLine}>
          {reviewCount === 1 ? t("counts.reviewOne") : t("counts.reviewMany", { count: reviewCount })}
          {" · "}
          <button className={styles.reviewLink} onClick={() => navigate(routes.wardrobe)} type="button">
            {t("home.review")}
          </button>
        </p>
      ) : null}
    </div>
  );
}
