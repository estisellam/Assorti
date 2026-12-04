import { useState, type FormEvent } from "react";

import { useAuth } from "../../contexts/AuthContext";
import styles from "./ChangePasswordCard.module.css";
import { useTranslation } from "react-i18next";

interface PasswordValues {
  confirmPassword: string;
  currentPassword: string;
  newPassword: string;
}

const emptyPasswords: PasswordValues = {
  confirmPassword: "",
  currentPassword: "",
  newPassword: "",
};

export function ChangePasswordCard() {
  const { t } = useTranslation();
  const { changePassword } = useAuth();
  const [values, setValues] = useState<PasswordValues>(emptyPasswords);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  function updateField<Field extends keyof PasswordValues>(
    field: Field,
    value: PasswordValues[Field],
  ): void {
    setValues((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();

    if (!values.currentPassword) {
      setError(t("ui.currentPasswordRequired"));
      setSuccess("");
      return;
    }

    if (values.newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      setSuccess("");
      return;
    }

    if (values.newPassword !== values.confirmPassword) {
      setError(t("ui.passwordsMismatch"));
      setSuccess("");
      return;
    }

    setError("");
    setSuccess("");
    setIsSaving(true);
    try {
      await changePassword({
        current_password: values.currentPassword,
        new_password: values.newPassword,
      });
      setSuccess(t("ui.passwordChanged"));
      setValues(emptyPasswords);
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : t("ui.passwordChangeFailed"));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form
      className={styles.form}
      id="security"
      noValidate
      onSubmit={(event) => {
        void handleSubmit(event);
      }}
    >
      <label className={styles.field}>
        <span>{t("ui.currentPassword")}</span>
        <input
          onChange={(event) => updateField("currentPassword", event.target.value)}
          type="password"
          value={values.currentPassword}
        />
      </label>
      <label className={styles.field}>
        <span>{t("ui.newPassword")}</span>
        <input
          onChange={(event) => updateField("newPassword", event.target.value)}
          type="password"
          value={values.newPassword}
        />
      </label>
      <label className={styles.field}>
        <span>{t("ui.confirmPassword")}</span>
        <input
          onChange={(event) => updateField("confirmPassword", event.target.value)}
          type="password"
          value={values.confirmPassword}
        />
      </label>

      {error ? <p className={styles.error}>{error}</p> : null}
      {success ? <p className={styles.success}>{success}</p> : null}

      <button className={styles.saveButton} disabled={isSaving} type="submit">
        {isSaving ? t("ui.changing") : t("ui.changePassword")}
      </button>
    </form>
  );
}
