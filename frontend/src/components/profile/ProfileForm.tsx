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
}

export function getInitialProfileValues(user: User): ProfileFormValues {
  const [firstName = "", ...rest] = user.display_name.trim().split(/\s+/);

  return {
    bio: "",
    birthDate: "",
    city: "",
    email: user.email,
    firstName,
    lastName: rest.join(" "),
    phone: "",
  };
}

export function ProfileForm({ user, values, onChange }: ProfileFormProps) {
  const [draft, setDraft] = useState(values);
  const [error, setError] = useState("");
  const [savedMessage, setSavedMessage] = useState("");

  useEffect(() => {
    setDraft(values);
  }, [values, user.id]);

  function updateField<Field extends keyof ProfileFormValues>(
    field: Field,
    value: ProfileFormValues[Field],
  ): void {
    setDraft((current) => ({ ...current, [field]: value }));
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>): void {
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

    setError("");
    onChange(draft);
    setSavedMessage("Profile details saved locally.");
  }

  return (
    <form className={styles.form} id="personal-info" noValidate onSubmit={handleSubmit}>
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
            onChange={(event) => updateField("birthDate", event.target.value)}
            type="date"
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

      <button className={styles.saveButton} type="submit">
        Save Information
      </button>
    </form>
  );
}
