import { Lock, Mail, UserRound } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { Button } from "../components/common/Button";
import { Card } from "../components/common/Card";
import { Input } from "../components/common/Input";
import { Logo } from "../components/common/Logo";
import { useAuth } from "../contexts/AuthContext";
import { routes } from "../routes/paths";
import type { ApiErrorPayload } from "../types/api";
import styles from "./LoginPage.module.css";

type RegistrationField = "display_name" | "email" | "password";
type FieldErrors = Partial<Record<RegistrationField, string>>;

function utf8Length(value: string): number {
  return Array.from(value).reduce((total, character) => {
    const point = character.codePointAt(0)!;
    return total + (point <= 0x7f ? 1 : point <= 0x7ff ? 2 : point <= 0xffff ? 3 : 4);
  }, 0);
}

function validate(displayName: string, email: string, password: string): FieldErrors {
  const errors: FieldErrors = {};
  const trimmedName = displayName.trim();
  const trimmedEmail = email.trim();

  if (!trimmedName) errors.display_name = "Enter your display name.";
  else if (Array.from(trimmedName).length > 255) {
    errors.display_name = "Display name must be 255 characters or fewer.";
  }

  if (!trimmedEmail) errors.email = "Enter your email address.";
  else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)) {
    errors.email = "Enter a valid email address.";
  }

  if (!password) errors.password = "Enter a password.";
  else if (Array.from(password).length < 8) {
    errors.password = "Password must be at least 8 characters.";
  } else if (Array.from(password).length > 128 || utf8Length(password) > 72) {
    errors.password = "Password is too long. It must fit within 72 UTF-8 bytes.";
  }
  return errors;
}

function mapServerError(error: unknown): { fieldErrors: FieldErrors; message: string | null } {
  const payload = error as { response?: { status?: number; data?: ApiErrorPayload } };
  const response = payload?.response;
  const code = response?.data?.error?.code;

  if (code === "EMAIL_ALREADY_REGISTERED") {
    return { fieldErrors: { email: "An account already uses this email. Sign in or use another email." }, message: null };
  }

  const issues = response?.data?.error?.details?.errors;
  if (response?.status === 422 && Array.isArray(issues)) {
    const fieldErrors: FieldErrors = {};
    for (const item of issues) {
      if (!item || typeof item !== "object") continue;
      const issue = item as { loc?: unknown[]; type?: unknown };
      const field = issue.loc?.[issue.loc.length - 1];
      if (field === "email") fieldErrors.email = "Enter a valid email address.";
      if (field === "display_name") {
        fieldErrors.display_name = issue.type === "string_too_long"
          ? "Display name must be 255 characters or fewer."
          : "Enter your display name.";
      }
      if (field === "password") {
        fieldErrors.password = issue.type === "string_too_short"
          ? "Password must be at least 8 characters."
          : "Password is too long. It must fit within 72 UTF-8 bytes.";
      }
    }
    return { fieldErrors, message: Object.keys(fieldErrors).length ? null : "Please check your details and try again." };
  }

  if (response?.status === 409) {
    return { fieldErrors: {}, message: "An account already uses this email. Sign in or use another email." };
  }
  if (!response && error instanceof Error) {
    return { fieldErrors: {}, message: error.message };
  }
  return { fieldErrors: {}, message: "Unable to create your account right now. Please try again." };
}

export function RegisterPage() {
  const { isAuthenticated, isInitializing, register } = useAuth();
  const navigate = useNavigate();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  if (!isInitializing && isAuthenticated) return <Navigate to={routes.dashboard} replace />;

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setError(null);
    const validationErrors = validate(displayName, email, password);
    setFieldErrors(validationErrors);
    if (Object.keys(validationErrors).length) return;

    setIsSubmitting(true);
    try {
      await register({ email: email.trim(), password, display_name: displayName.trim() });
      navigate(routes.dashboard, { replace: true });
    } catch (registrationError) {
      const mapped = mapServerError(registrationError);
      setFieldErrors(mapped.fieldErrors);
      setError(mapped.message);
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <main className={styles.page}>
      <Card className={styles.panel}>
        <Logo className={styles.brand} />
        <h1 className={styles.title}>Create your account</h1>
        <p className={styles.subtitle}>Start curating a wardrobe that feels like you.</p>

        <form aria-busy={isSubmitting} className={styles.form} noValidate onSubmit={handleSubmit}>
          {error ? <p className={styles.error} role="alert">{error}</p> : null}
          <div className={styles.fieldGroup}>
            <Input
              autoComplete="name"
              aria-describedby={fieldErrors.display_name ? "display-name-error" : undefined}
              aria-invalid={Boolean(fieldErrors.display_name)}
              icon={<UserRound aria-hidden="true" color="var(--color-blush)" size={20} />}
              id="display-name"
              label="Display name"
              maxLength={255}
              onChange={(event) => setDisplayName(event.target.value)}
              required
              value={displayName}
            />
            {fieldErrors.display_name ? <p className={styles.fieldError} id="display-name-error">{fieldErrors.display_name}</p> : null}
          </div>
          <div className={styles.fieldGroup}>
            <Input
              autoComplete="email"
              aria-describedby={fieldErrors.email ? "email-error" : undefined}
              aria-invalid={Boolean(fieldErrors.email)}
              icon={<Mail aria-hidden="true" color="var(--color-blush)" size={20} />}
              id="email"
              label="Email"
              onChange={(event) => setEmail(event.target.value)}
              required
              type="email"
              value={email}
            />
            {fieldErrors.email ? <p className={styles.fieldError} id="email-error">{fieldErrors.email}</p> : null}
          </div>
          <div className={styles.fieldGroup}>
            <Input
              autoComplete="new-password"
              aria-describedby={fieldErrors.password ? "password-error" : "password-hint"}
              aria-invalid={Boolean(fieldErrors.password)}
              icon={<Lock aria-hidden="true" color="var(--color-blush)" size={20} />}
              id="password"
              label="Password"
              maxLength={128}
              onChange={(event) => setPassword(event.target.value)}
              required
              type="password"
              value={password}
            />
            {fieldErrors.password ? (
              <p className={styles.fieldError} id="password-error">{fieldErrors.password}</p>
            ) : (
              <p className={styles.hint} id="password-hint">At least 8 characters; maximum 72 UTF-8 bytes.</p>
            )}
          </div>
          <Button className={styles.submit} disabled={isSubmitting} type="submit">
            {isSubmitting ? "Creating account" : "Create account"}
          </Button>
        </form>
        <p className={styles.switchPrompt}>
          Already have an account? <Link to={routes.login}>Sign in</Link>
        </p>
        <footer className={styles.footer}>
          <Link to={routes.accessibility}>Accessibility statement</Link>
        </footer>
      </Card>
    </main>
  );
}
