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

// Birth date is optional and empty by default (no pre-filled date). A native
// type="date" input renders today's date when empty in Safari, which read as a default,
// so it's built from three plain selects (day/month/year) instead — none of which can
// ever resolve to "today" by accident.
export function isValidBirthDate(value: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const date = new Date(`${value}T00:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().startsWith(value) && date <= new Date();
}

const MONTHS = [
  { value: "01", label: "January" },
  { value: "02", label: "February" },
  { value: "03", label: "March" },
  { value: "04", label: "April" },
  { value: "05", label: "May" },
  { value: "06", label: "June" },
  { value: "07", label: "July" },
  { value: "08", label: "August" },
  { value: "09", label: "September" },
  { value: "10", label: "October" },
  { value: "11", label: "November" },
  { value: "12", label: "December" },
];

const DAYS = Array.from({ length: 31 }, (_, index) => String(index + 1).padStart(2, "0"));

const CURRENT_YEAR = new Date().getFullYear();
const YEARS = Array.from({ length: 96 }, (_, index) => String(CURRENT_YEAR - 5 - index));

interface BirthDateParts {
  day: string;
  month: string;
  year: string;
}

function parseBirthDate(value: string): BirthDateParts {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) {
    return { day: "", month: "", year: "" };
  }
  return { year: match[1], month: match[2], day: match[3] };
}

function composeBirthDate(parts: BirthDateParts): string {
  if (!parts.day || !parts.month || !parts.year) {
    return "";
  }
  return `${parts.year}-${parts.month}-${parts.day}`;
}

interface BirthDatePickerProps {
  value: string;
  onChange: (value: string) => void;
}

function BirthDatePicker({ value, onChange }: BirthDatePickerProps) {
  // Local state is the source of truth while editing: composeBirthDate only
  // produces a non-empty string once all three parts are set, so deriving
  // `parts` from the (still-empty) composed value on every keystroke would
  // discard the day/month the user already picked before the third is set.
  const [parts, setParts] = useState<BirthDateParts>(() => parseBirthDate(value));
  const isEmpty = !parts.day && !parts.month && !parts.year;

  function updatePart(field: keyof BirthDateParts, next: string): void {
    const nextParts = { ...parts, [field]: next };
    setParts(nextParts);
    onChange(composeBirthDate(nextParts));
  }

  function clear(): void {
    setParts({ day: "", month: "", year: "" });
    onChange("");
  }

  return (
    <fieldset className={styles.birthDate}>
      <legend>Birth date (optional)</legend>
      <div className={styles.birthDateRow}>
        <label>
          <span className="srOnly">Birth day</span>
          <select onChange={(event) => updatePart("day", event.target.value)} value={parts.day}>
            <option value="">Day</option>
            {DAYS.map((day) => (
              <option key={day} value={day}>
                {day}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="srOnly">Birth month</span>
          <select onChange={(event) => updatePart("month", event.target.value)} value={parts.month}>
            <option value="">Month</option>
            {MONTHS.map((month) => (
              <option key={month.value} value={month.value}>
                {month.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="srOnly">Birth year</span>
          <select onChange={(event) => updatePart("year", event.target.value)} value={parts.year}>
            <option value="">Year</option>
            {YEARS.map((year) => (
              <option key={year} value={year}>
                {year}
              </option>
            ))}
          </select>
        </label>
        <button className={styles.clearBirthDate} disabled={isEmpty} onClick={clear} type="button">
          Clear
        </button>
      </div>
    </fieldset>
  );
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
        <BirthDatePicker
          key={user.id}
          onChange={(value) => updateField("birthDate", value)}
          value={draft.birthDate}
        />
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
