import type { User } from "../../types/auth";
import { ProfilePhotoActions, ProfilePhotoUploader } from "./ProfilePhotoUploader";
import styles from "./ProfileHeader.module.css";

interface ProfileHeaderProps {
  photoUrl: string | null;
  user: User;
  onPhotoChange: (file: File | null) => Promise<string | null>;
}

export function ProfileHeader({ photoUrl, user, onPhotoChange }: ProfileHeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.identity}>
        <ProfilePhotoUploader displayName={user.display_name} photoUrl={photoUrl} />
        <div>
          <span className={styles.kicker}>mon profil</span>
          <h1>{user.display_name}</h1>
          <p className={styles.email}>{user.email}</p>
        </div>
      </div>

      <ProfilePhotoActions hasPhoto={Boolean(photoUrl)} onChange={onPhotoChange} />
    </header>
  );
}
