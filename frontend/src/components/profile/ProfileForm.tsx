import { useEffect, useState, type FormEvent } from "react";

import type { User } from "../../types/auth";
import styles from "./ProfileForm.module.css";

export interface ProfileFormValues {
  bio: string;
  birthDate: string;
  city: string;
  email: string;
  firstName: string;
  lastName: string;
  phone: string;
}

interface ProfileFormProps {
  user: User;
  values: ProfileFormValues;
  onChange: (values: ProfileFormValues) => void;
  onSave: (values: ProfileFormValues) => Promise<void>;
}

function isStringRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function getInitialProfileValues(user: User): ProfileFormValues {
  const savedProfile = user.style_preferences?.profile;
  const profile = isStringRecord(savedProfile) ? savedProfile : {};
  const [fallbackFirstName = "", ...fallbackRest] = user.display_name.trim().split(/\s+/);

  function stringField(key: string, fallback: string): string {
    const value = profile[key];
    return typeof value === "string" && value ? value : fallback;
  }

  return {
    bio: stringField("bio", ""),
    birthDate: stringField("birth_date", ""),
    city: stringField("city", ""),
    email: user.email,
    firstName: stringField("first_name", fallbackFirstName),
    lastName: stringField("last_name", fallbackRest.join(" ")),
    phone: stringField("phone", ""),
  };
}

// Birth date is optional free text in YYYY-MM-DD (same as mobile). A native
// type="date" input renders today's date when empty in Safari, which read as a default.
export function isValidBirthDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(value) && date <= new Date();
}

export function ProfileForm({ user, values, onChange, onSave }: ProfileFormProps) {
  const [draft, setDraft] = useState(values);
  const [error, setError] = useState("");
  const [savedMessage, setSavedMessage] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  useEffect(() => {
    setDraft(values);
  }, [values, user.id]);

  function updateField<Field extends keyof ProfileFormValues>(
    field: Field,
    value: ProfileFormValues[Field],
  ): void {
    setDraft((current) => ({ ...current, [field]: value }));
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();

    if (!draft.firstName.trim()) {
      setError("First name is required.");
      setSavedMessage("");
      return;
    }

    if (!draft.email.includes("@")) {
      setError("Enter a valid email address.");
      setSavedMessage("");
      return;
    }

    if (draft.birthDate.trim() && !isValidBirthDate(draft.birthDate.trim())) {
      setError("Enter birth date as YYYY-MM-DD, or leave it empty.");
      setSavedMessage("");
      return;
    }

    setError("");
    setSavedMessage("");
    setIsSaving(true);
    try {
      await onSave(draft);
      onChange(draft);
      setSavedMessage("Profile details saved.");
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "Failed to save profile.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form
      className={styles.form}
      id="personal-info"
      noValidate
      onSubmit={(event) => {
        void handleSubmit(event);
      }}
    >
      <div className={styles.grid}>
        <label className={styles.field}>
          <span>First Name</span>
          <input
            onChange={(event) => updateField("firstName", event.target.value)}
            value={draft.firstName}
          />
        </label>
        <label className={styles.field}>
          <span>Last Name</span>
          <input
            onChange={(event) => updateField("lastName", event.target.value)}
            value={draft.lastName}
          />
        </label>
        <label className={styles.field}>
          <span>Email</span>
          <input
            onChange={(event) => updateField("email", event.target.value)}
            type="email"
            value={draft.email}
          />
        </label>
        <label className={styles.field}>
          <span>Phone</span>
          <input
            onChange={(event) => updateField("phone", event.target.value)}
            type="tel"
            value={draft.phone}
          />
        </label>
        <label className={styles.field}>
          <span>Birth Date</span>
          <input
            autoComplete="bday"
            inputMode="numeric"
            onChange={(event) => updateField("birthDate", event.target.value)}
            placeholder="YYYY-MM-DD"
            type="text"
            value={draft.birthDate}
          />
        </label>
        <label className={styles.field}>
          <span>City</span>
          <input
            onChange={(event) => updateField("city", event.target.value)}
            value={draft.city}
          />
        </label>
      </div>

      <label className={styles.field}>
        <span>Bio</span>
        <textarea
          onChange={(event) => updateField("bio", event.target.value)}
          rows={5}
          value={draft.bio}
        />
      </label>

      {error ? <p className={styles.error}>{error}</p> : null}
      {savedMessage ? <p className={styles.success}>{savedMessage}</p> : null}

      <button className={styles.saveButton} disabled={isSaving} type="submit">
        {isSaving ? "Saving..." : "Save Information"}
      </button>
    </form>
  );
}
