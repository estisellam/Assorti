import { CalendarDays, Mail, MapPin, Sparkles } from "lucide-react";

import type { User } from "../../types/auth";
import { formatShortDate } from "../../utils/format";
import { ProfilePhotoUploader } from "./ProfilePhotoUploader";
import styles from "./ProfileHeader.module.css";

interface ProfileHeaderProps {
  city: string;
  photoUrl: string | null;
  user: User;
  onPhotoChange: (file: File | null) => Promise<string | null>;
}

export function ProfileHeader({
  city,
  photoUrl,
  user,
  onPhotoChange,
}: ProfileHeaderProps) {
  return (
    <header className={styles.header}>
      <ProfilePhotoUploader
        displayName={user.display_name}
        onChange={onPhotoChange}
        photoUrl={photoUrl}
      />

      <div className={styles.identity}>
        <span className={styles.kicker}>Profile</span>
        <h1>{user.display_name}</h1>
        <div className={styles.meta}>
          <span>
            <Mail aria-hidden="true" size={16} />
            {user.email}
          </span>
          <span>
            <CalendarDays aria-hidden="true" size={16} />
            Member since {formatShortDate(user.created_at)}
          </span>
          {city ? (
            <span>
              <MapPin aria-hidden="true" size={16} />
              {city}
            </span>
          ) : null}
        </div>
        <div className={styles.badge}>
          <Sparkles aria-hidden="true" size={16} />
          Assortie Member
        </div>
      </div>

      <div className={styles.quickActions} aria-label="Profile quick actions">
        <a href="#personal-info">Edit Info</a>
        <a href="#style-preferences">Style Preferences</a>
        <a href="#security">Security</a>
      </div>
    </header>
  );
}
