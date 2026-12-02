import { useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";

import { Button } from "../components/common/Button";
import { routes } from "../routes/paths";
import styles from "./OnboardingPage.module.css";

export function OnboardingPage() {
  const navigate = useNavigate();
  const { t } = useTranslation();

  return (
    <div className={styles.page}>
      <div className={styles.copy}>
        <h1>{t("onboarding.title")}</h1>
        <p className={styles.lede}>{t("onboarding.lede")}</p>

        <ol className={styles.steps}>
          <li>{t("onboarding.step1")}</li>
          <li>{t("onboarding.step2")}</li>
          <li>{t("onboarding.step3")}</li>
        </ol>

        <p className={styles.note}>{t("onboarding.note")}</p>
        <p className={styles.note}>{t("onboarding.photosStay")}</p>

        <div className={styles.actions}>
          <Button onClick={() => navigate(`${routes.wardrobe}?batch=1`)} type="button">
            {t("onboarding.several")}
          </Button>
          <Button
            onClick={() => navigate(`${routes.wardrobe}/new`)}
            type="button"
            variant="secondary"
          >
            {t("onboarding.piece")}
          </Button>
        </div>
      </div>

      <figure className={styles.portrait}>
        <img alt={t("onboarding.alt")} src="/brand/adle in the city.png" />
        <figcaption>{t("onboarding.caption")}</figcaption>
      </figure>
    </div>
  );
}
