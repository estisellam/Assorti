import { useState, type FormEvent } from "react";

import { ChangePasswordCard } from "./ChangePasswordCard";
import { DeleteAccountCard } from "./DeleteAccountCard";
import styles from "./AccountSettings.module.css";

interface AccountSettingsProps {
  email: string;
  onSaveEmail: (email: string) => Promise<void>;
}

type OpenSection = "email" | "password" | "delete" | null;

export function AccountSettings({ email, onSaveEmail }: AccountSettingsProps) {
  const [open, setOpen] = useState<OpenSection>(null);
  const [emailDraft, setEmailDraft] = useState(email);
  const [emailError, setEmailError] = useState("");
  const [isSaving, setIsSaving] = useState(false);

  function toggle(section: OpenSection): void {
    setOpen((current) => (current === section ? null : section));
    setEmailDraft(email);
    setEmailError("");
  }

  async function handleEmailSubmit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();

    if (!emailDraft.includes("@")) {
      setEmailError("Enter a valid email address.");
      return;
    }

    setEmailError("");
    setIsSaving(true);
    try {
      await onSaveEmail(emailDraft.trim());
      setOpen(null);
    } catch (saveError) {
      setEmailError(saveError instanceof Error ? saveError.message : "Failed to change email.");
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <div className={styles.rows}>
      <div className={styles.row}>
        <div>
          <span className={styles.label}>Email</span>
          <p className={styles.value}>{email}</p>
        </div>
        <button className={styles.link} onClick={() => toggle("email")} type="button">
          {open === "email" ? "Cancel" : "Change"}
        </button>
      </div>
      {open === "email" ? (
        <form className={styles.inlineForm} onSubmit={(event) => void handleEmailSubmit(event)}>
          <label>
            <span className="srOnly">New email</span>
            <input
              onChange={(event) => setEmailDraft(event.target.value)}
              type="email"
              value={emailDraft}
            />
          </label>
          {emailError ? <p className={styles.error}>{emailError}</p> : null}
          <button disabled={isSaving} type="submit">
            {isSaving ? "Saving..." : "Save"}
          </button>
        </form>
      ) : null}

      <div className={styles.row}>
        <div>
          <span className={styles.label}>Password</span>
          <p className={styles.value}>Keep your account secure</p>
        </div>
        <button className={styles.link} onClick={() => toggle("password")} type="button">
          {open === "password" ? "Cancel" : "Change"}
        </button>
      </div>
      {open === "password" ? (
        <div className={styles.inlineForm}>
          <ChangePasswordCard />
        </div>
      ) : null}

      <div className={styles.row}>
        <div>
          <span className={styles.label}>Delete account</span>
          <p className={styles.value}>Removes your wardrobe, looks and chats for good</p>
        </div>
        <button className={styles.linkDanger} onClick={() => toggle("delete")} type="button">
          {open === "delete" ? "Cancel" : "Delete…"}
        </button>
      </div>
      {open === "delete" ? (
        <div className={styles.inlineForm}>
          <DeleteAccountCard />
        </div>
      ) : null}
    </div>
  );
}
