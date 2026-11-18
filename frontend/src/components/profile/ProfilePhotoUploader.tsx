import { Camera, Trash2, Upload } from "lucide-react";
import { useEffect, useState, type ChangeEvent } from "react";

import styles from "./ProfilePhotoUploader.module.css";

interface ProfilePhotoUploaderProps {
  displayName: string;
  photoUrl: string | null;
  onChange: (file: File | null) => Promise<string | null>;
}

export function ProfilePhotoUploader({
  displayName,
  photoUrl,
  onChange,
}: ProfilePhotoUploaderProps) {
  const [previewUrl, setPreviewUrl] = useState<string | null>(photoUrl);
  const initial = displayName.charAt(0).toUpperCase() || "A";

  useEffect(() => {
    setPreviewUrl(photoUrl);
  }, [photoUrl]);

  useEffect(
    () => () => {
      if (previewUrl?.startsWith("blob:")) {
        URL.revokeObjectURL(previewUrl);
      }
    },
    [previewUrl],
  );

  function handleFileChange(event: ChangeEvent<HTMLInputElement>): void {
    const [file] = Array.from(event.target.files ?? []);

    if (!file || !file.type.startsWith("image/")) {
      return;
    }

    if (previewUrl?.startsWith("blob:")) {
      URL.revokeObjectURL(previewUrl);
    }

    const nextUrl = URL.createObjectURL(file);
    setPreviewUrl(nextUrl);
    void onChange(file).then((savedUrl) => {
      if (savedUrl) {
        setPreviewUrl(savedUrl);
      }
    });
  }

  function removePhoto(): void {
    if (previewUrl?.startsWith("blob:")) {
      URL.revokeObjectURL(previewUrl);
    }

    setPreviewUrl(null);
    void onChange(null);
  }

  return (
    <div className={styles.uploader}>
      <div className={styles.photo}>
        {previewUrl ? (
          <img alt={`${displayName} profile`} src={previewUrl} />
        ) : (
          <span>{initial}</span>
        )}
        <Camera aria-hidden="true" className={styles.camera} size={20} />
      </div>

      <div className={styles.actions}>
        <label className={styles.uploadButton}>
          <Upload aria-hidden="true" size={16} />
          Upload
          <input accept="image/*" onChange={handleFileChange} type="file" />
        </label>
        <button className={styles.removeButton} onClick={removePhoto} type="button">
          <Trash2 aria-hidden="true" size={16} />
          Remove
        </button>
      </div>
    </div>
  );
}
