import { useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";

import { Button } from "../components/common/Button";
import { Card } from "../components/common/Card";
import { Logo } from "../components/common/Logo";
import { useAuth } from "../contexts/AuthContext";
import layout from "./LoginPage.module.css";
import styles from "./ConsentPage.module.css";

export function ConsentPage() {
  const { t } = useTranslation();
  const { acceptTerms, logout } = useAuth();
  const [agreed, setAgreed] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (!agreed) return;
    setError(null);
    setIsSubmitting(true);
    try {
      await acceptTerms();
    } catch (consentError) {
      setError(consentError instanceof Error ? consentError.message : t("consent.unable"));
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className={layout.page}>
      <Card className={layout.panel}>
        <Logo className={layout.brand} />
        <h1 className={layout.title}>{t("consent.title")}</h1>
        <p className={styles.draft}>{t("consent.draft")}</p>
        <p className={styles.terms}>{t("consent.body")}</p>
        <form className={layout.form} onSubmit={handleSubmit}>
          {error ? (
            <p className={layout.error} role="alert">
              {error}
            </p>
          ) : null}
          <label className={styles.agree}>
            <input
              checked={agreed}
              onChange={(event) => setAgreed(event.target.checked)}
              type="checkbox"
            />
            <span>{t("consent.agree")}</span>
          </label>
          <Button className={layout.submit} disabled={!agreed || isSubmitting} type="submit">
            {isSubmitting ? t("consent.saving") : t("consent.continue")}
          </Button>
        </form>
        <p className={layout.switchPrompt}>
          <Button onClick={logout} type="button" variant="ghost">
            {t("common.signOut")}
          </Button>
        </p>
      </Card>
    </main>
  );
}
