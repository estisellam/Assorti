import { Lock, Mail } from "lucide-react";
import { FormEvent, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";

import { Button } from "../components/common/Button";
import { Card } from "../components/common/Card";
import { Input } from "../components/common/Input";
import { LanguageToggle } from "../components/common/LanguageToggle";
import { Logo } from "../components/common/Logo";
import { useAuth } from "../contexts/AuthContext";
import { routes } from "../routes/paths";
import styles from "./LoginPage.module.css";

interface LocationState {
  from?: {
    pathname?: string;
  };
}

export function LoginPage() {
  const { t } = useTranslation();
  const { isAuthenticated, isInitializing, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const state = location.state as LocationState | null;
  const redirectTo = state?.from?.pathname || routes.dashboard;

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!isInitializing && isAuthenticated) {
    return <Navigate to={redirectTo} replace />;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setError(null);

    if (!email.trim()) {
      setError(t("auth.emailRequired"));
      return;
    }

    if (!password) {
      setError(t("auth.passwordRequired"));
      return;
    }

    setIsSubmitting(true);

    try {
      await login({ email, password });
      navigate(redirectTo, { replace: true });
    } catch (loginError) {
      const message = loginError instanceof Error ? loginError.message : "";
      setError(
        /invalid email or password/i.test(message)
          ? t("auth.invalidCredentials")
          : message || t("auth.unableSignIn"),
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className={styles.page}>
      <Card className={styles.panel}>
        <LanguageToggle />
        <Logo className={styles.brand} />
        <h1 className={styles.title}>{t("auth.welcome")}</h1>
        <p className={styles.subtitle}>{t("auth.signInSubtitle")}</p>

        <form
          aria-busy={isSubmitting}
          className={styles.form}
          noValidate
          onSubmit={handleSubmit}
        >
          {error ? (
            <p className={styles.error} role="alert">
              {error}
            </p>
          ) : null}
          <Input
            autoComplete="email"
            icon={<Mail aria-hidden="true" color="var(--color-blush)" size={20} />}
            id="email"
            label={t("common.email")}
            onChange={(event) => setEmail(event.target.value)}
            required
            type="email"
            value={email}
          />
          <Input
            autoComplete="current-password"
            icon={<Lock aria-hidden="true" color="var(--color-blush)" size={20} />}
            id="password"
            label={t("common.password")}
            onChange={(event) => setPassword(event.target.value)}
            required
            type="password"
            value={password}
          />
          <Button className={styles.submit} disabled={isSubmitting} type="submit">
            {isSubmitting ? t("common.signingIn") : t("common.signIn")}
          </Button>
        </form>
        <p className={styles.switchPrompt}>
          {t("auth.needAccount")} <Link to={routes.register}>{t("auth.createOne")}</Link>
        </p>
        <footer className={styles.footer}>
          <Link to={routes.accessibility}>{t("auth.a11yStatement")}</Link>
        </footer>
      </Card>
    </main>
  );
}
