import { useState, type FormEvent } from "react";

import styles from "./ChangePasswordCard.module.css";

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
  const [values, setValues] = useState<PasswordValues>(emptyPasswords);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  function updateField<Field extends keyof PasswordValues>(
    field: Field,
    value: PasswordValues[Field],
  ): void {
    setValues((current) => ({ ...current, [field]: value }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();

    if (!values.currentPassword) {
      setError("Current password is required.");
      setSuccess("");
      return;
    }

    if (values.newPassword.length < 8) {
      setError("New password must be at least 8 characters.");
      setSuccess("");
      return;
    }

    if (values.newPassword !== values.confirmPassword) {
      setError("Passwords do not match.");
      setSuccess("");
      return;
    }

    setError("");
    setSuccess("Password validation passed. Backend integration is pending.");
    setValues(emptyPasswords);
  }

  return (
    <form className={styles.form} id="security" noValidate onSubmit={handleSubmit}>
      <label className={styles.field}>
        <span>Current Password</span>
        <input
          onChange={(event) => updateField("currentPassword", event.target.value)}
          type="password"
          value={values.currentPassword}
        />
      </label>
      <label className={styles.field}>
        <span>New Password</span>
        <input
          onChange={(event) => updateField("newPassword", event.target.value)}
          type="password"
          value={values.newPassword}
        />
      </label>
      <label className={styles.field}>
        <span>Confirm Password</span>
        <input
          onChange={(event) => updateField("confirmPassword", event.target.value)}
          type="password"
          value={values.confirmPassword}
        />
      </label>

      {error ? <p className={styles.error}>{error}</p> : null}
      {success ? <p className={styles.success}>{success}</p> : null}

      <button className={styles.saveButton} type="submit">
        Change Password
      </button>
    </form>
  );
}
