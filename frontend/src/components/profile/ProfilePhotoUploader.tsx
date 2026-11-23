import type { ChangeEvent } from "react";

import styles from "./ProfilePhotoUploader.module.css";

interface ProfilePhotoUploaderProps {
  displayName: string;
  photoUrl: string | null;
}

export function ProfilePhotoUploader({ displayName, photoUrl }: ProfilePhotoUploaderProps) {
  const initial = displayName.charAt(0).toUpperCase() || "A";

  return (
    <div className={styles.photo}>
      {photoUrl ? <img alt={`${displayName} profile`} src={photoUrl} /> : <span>{initial}</span>}
    </div>
  );
}

interface ProfilePhotoActionsProps {
  hasPhoto: boolean;
  onChange: (file: File | null) => Promise<string | null>;
}

export function ProfilePhotoActions({ hasPhoto, onChange }: ProfilePhotoActionsProps) {
  function handleFileChange(event: ChangeEvent<HTMLInputElement>): void {
    const [file] = Array.from(event.target.files ?? []);
    if (file?.type.startsWith("image/")) {
      void onChange(file);
    }
    event.target.value = "";
  }

  return (
    <div className={styles.actions}>
      <label className={styles.uploadLink}>
        Change photo
        <input accept="image/*" onChange={handleFileChange} type="file" />
      </label>
      {hasPhoto ? (
        <button className={styles.removeLink} onClick={() => void onChange(null)} type="button">
          Remove
        </button>
      ) : null}
    </div>
  );
}
