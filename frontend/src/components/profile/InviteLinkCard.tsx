import { useState } from "react";

import { Button } from "../common/Button";
import { useAuth } from "../../contexts/AuthContext";
import styles from "./InviteLinkCard.module.css";
import { useTranslation } from "react-i18next";

export function InviteLinkCard() {
  const { t } = useTranslation();
  const { createInvite } = useAuth();
  const [inviteUrl, setInviteUrl] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [isCreating, setIsCreating] = useState(false);

  async function handleCreate(): Promise<void> {
    setError(null);
    setIsCreating(true);
    try {
      const created = await createInvite();
      setInviteUrl(created.invite_url);
      setExpiresAt(created.expires_at);
    } catch (createError) {
      setError(createError instanceof Error ? createError.message : t("ui.inviteFailed"));
    } finally {
      setIsCreating(false);
    }
  }

  const expiresLabel = expiresAt
    ? new Date(expiresAt).toLocaleDateString("en-GB", {
        day: "numeric",
        month: "long",
        year: "numeric",
        timeZone: "UTC",
      })
    : null;

  return (
    <div className={styles.wrap}>
      <p className={styles.note}>
        The link works once. The person who opens it can create an account.
      </p>
      {error ? (
        <p className={styles.error} role="alert">
          {error}
        </p>
      ) : null}
      {inviteUrl ? (
        <label className={styles.linkField}>
          Invite link
          <input aria-label={t("ui.inviteLink")} readOnly value={inviteUrl} />
          {expiresLabel ? <span className={styles.expires}>Expires {expiresLabel}.</span> : null}
        </label>
      ) : null}
      <Button disabled={isCreating} onClick={() => void handleCreate()} type="button">
        {isCreating ? t("ui.creatingLink") : t("ui.createInviteLink")}
      </Button>
    </div>
  );
}
