import { useEffect, useState } from "react";

import { AccountInformation } from "../components/profile/AccountInformation";
import { ChangePasswordCard } from "../components/profile/ChangePasswordCard";
import { ProfileCard } from "../components/profile/ProfileCard";
import {
  getInitialProfileValues,
  ProfileForm,
  type ProfileFormValues,
} from "../components/profile/ProfileForm";
import { ProfileHeader } from "../components/profile/ProfileHeader";
import { ProfileSkeleton } from "../components/profile/ProfileSkeleton";
import { ProfileStatistics } from "../components/profile/ProfileStatistics";
import { RecentActivity } from "../components/profile/RecentActivity";
import {
  StylePreferences,
  type StylePreferencesValues,
} from "../components/profile/StylePreferences";
import { useAuth } from "../contexts/AuthContext";
import { useProfileData } from "../hooks/useProfileData";
import {
  deleteProfileAvatar,
  uploadProfileAvatar,
} from "../services/profileService";
import { resolveMediaUrl } from "../utils/imageUrl";
import styles from "./ProfilePage.module.css";

const defaultPreferences: StylePreferencesValues = {
  brands: ["COS", "Toteme"],
  colors: ["Black", "Ivory", "Olive"],
  occasions: ["Work", "Weekend"],
  seasons: ["All season"],
  styles: ["Minimal", "Elegant"],
};

export function ProfilePage() {
  const { refreshUser } = useAuth();
  const { error, isLoading, recentActivity, stats, user } = useProfileData();
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [formValues, setFormValues] = useState<ProfileFormValues | null>(null);
  const [preferences, setPreferences] =
    useState<StylePreferencesValues>(defaultPreferences);

  useEffect(() => {
    if (!user) {
      return;
    }

    setPhotoUrl(user.avatar_url);
    setFormValues(getInitialProfileValues(user));

    const savedPreferences = user.style_preferences;
    if (savedPreferences && typeof savedPreferences === "object") {
      setPreferences((current) => ({
        brands: Array.isArray(savedPreferences.brands)
          ? savedPreferences.brands.filter((value): value is string => typeof value === "string")
          : current.brands,
        colors: Array.isArray(savedPreferences.colors)
          ? savedPreferences.colors.filter((value): value is string => typeof value === "string")
          : current.colors,
        occasions: Array.isArray(savedPreferences.occasions)
          ? savedPreferences.occasions.filter(
              (value): value is string => typeof value === "string",
            )
          : current.occasions,
        seasons: Array.isArray(savedPreferences.seasons)
          ? savedPreferences.seasons.filter((value): value is string => typeof value === "string")
          : current.seasons,
        styles: Array.isArray(savedPreferences.styles)
          ? savedPreferences.styles.filter((value): value is string => typeof value === "string")
          : current.styles,
      }));
    }
  }, [user]);

  if (isLoading) {
    return <ProfileSkeleton />;
  }

  if (error || !user || !formValues) {
    return (
      <div className={styles.error} role="alert">
        {error || "Profile is unavailable."}
      </div>
    );
  }

  const displayName = `${formValues.firstName} ${formValues.lastName}`.trim();
  const displayUser = {
    ...user,
    display_name: displayName || user.display_name,
    email: formValues.email || user.email,
  };

  async function handlePhotoChange(file: File | null): Promise<string | null> {
    const updatedUser = file
      ? await uploadProfileAvatar(file)
      : await deleteProfileAvatar();
    await refreshUser();
    const nextPhotoUrl = updatedUser.avatar_url;
    setPhotoUrl(nextPhotoUrl);
    return resolveMediaUrl(nextPhotoUrl);
  }

  return (
    <div className={styles.page}>
      <ProfileHeader
        city={formValues.city}
        onPhotoChange={handlePhotoChange}
        photoUrl={resolveMediaUrl(photoUrl)}
        user={displayUser}
      />

      <div className={styles.contentGrid}>
        <div className={styles.mainColumn}>
          <ProfileCard eyebrow="Personal" title="Personal Information">
            <ProfileForm
              onChange={setFormValues}
              user={user}
              values={formValues}
            />
          </ProfileCard>

          <ProfileCard eyebrow="Taste" title="Style Preferences">
            <StylePreferences onChange={setPreferences} values={preferences} />
          </ProfileCard>

          <ProfileCard eyebrow="Security" title="Change Password">
            <ChangePasswordCard />
          </ProfileCard>
        </div>

        <aside className={styles.sideColumn}>
          <ProfileCard eyebrow="Account" title="Account Information">
            <AccountInformation user={displayUser} />
          </ProfileCard>

          <ProfileCard eyebrow="Wardrobe" title="Wardrobe Statistics">
            <ProfileStatistics stats={stats} />
          </ProfileCard>

          <ProfileCard eyebrow="Timeline" title="Recent Activity">
            <RecentActivity items={recentActivity} />
          </ProfileCard>
        </aside>
      </div>
    </div>
  );
}
