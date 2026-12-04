import { useEffect, useState } from "react";
import { useTranslation } from "react-i18next";

import { AccountSettings } from "../components/profile/AccountSettings";
import { InviteLinkCard } from "../components/profile/InviteLinkCard";
import { AppearanceSettings } from "../components/profile/AppearanceSettings";
import { ProfileCard } from "../components/profile/ProfileCard";
import {
  getInitialProfileValues,
  ProfileForm,
  type ProfileFormValues,
} from "../components/profile/ProfileForm";
import { ProfileHeader } from "../components/profile/ProfileHeader";
import { ProfileSkeleton } from "../components/profile/ProfileSkeleton";
import {
  StylePreferences,
  type StylePreferencesValues,
} from "../components/profile/StylePreferences";
import { useAuth } from "../contexts/AuthContext";
import { useProfileData } from "../hooks/useProfileData";
import type { UpdateProfilePayload } from "../types/auth";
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
  const { t } = useTranslation();
  const { refreshUser, updateProfile } = useAuth();
  const { error, isLoading, user } = useProfileData();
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

    const rawTaste = user.style_preferences?.taste;
    const savedPreferences =
      typeof rawTaste === "object" && rawTaste !== null
        ? (rawTaste as Record<string, unknown>)
        : null;
    if (savedPreferences) {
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
        {error || t("profile.unavailable")}
      </div>
    );
  }

  const displayName = `${formValues.firstName} ${formValues.lastName}`.trim();
  const displayUser = {
    ...user,
    display_name: displayName || user.display_name,
  };

  // update_profile replaces the whole "profile" sub-dict on the backend, so every
  // save (whether triggered from "About you" or the Account email row) must resend
  // every field — fields with no web UI (phone, bio, gender, address, postal_code)
  // are read back from what's already stored so a save from here can't erase them.
  function buildPayload(overrides: Partial<ProfileFormValues> & { email?: string }): UpdateProfilePayload {
    const values = { ...formValues!, ...overrides };
    const savedProfile = user!.style_preferences?.profile;
    const existingProfile =
      typeof savedProfile === "object" && savedProfile !== null
        ? (savedProfile as Record<string, unknown>)
        : {};
    function existingField(key: string): string {
      const value = existingProfile[key];
      return typeof value === "string" ? value : "";
    }

    return {
      email: (overrides.email ?? user!.email).trim(),
      first_name: values.firstName.trim(),
      last_name: values.lastName.trim(),
      phone: existingField("phone"),
      birth_date: values.birthDate.trim(),
      gender: existingField("gender"),
      address: existingField("address"),
      city: values.city.trim(),
      postal_code: existingField("postal_code"),
      bio: existingField("bio"),
    };
  }

  async function handleProfileSave(values: ProfileFormValues): Promise<void> {
    await updateProfile(buildPayload(values));
  }

  async function handleEmailSave(email: string): Promise<void> {
    await updateProfile(buildPayload({ email }));
  }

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
        onPhotoChange={handlePhotoChange}
        photoUrl={resolveMediaUrl(photoUrl)}
        user={displayUser}
      />

      <ProfileCard
        description={t("profile.personalBody")}
        title={t("profile.personalTitle")}
      >
        <ProfileForm
          onChange={setFormValues}
          onSave={handleProfileSave}
          user={user}
          values={formValues}
        />
      </ProfileCard>

      <ProfileCard
        description={t("profile.styleBody")}
        title={t("profile.styleTitle")}
      >
        <StylePreferences onChange={setPreferences} values={preferences} />
      </ProfileCard>

      <ProfileCard description={t("profile.appearanceBody")} title={t("profile.appearanceTitle")}>
        <AppearanceSettings />
      </ProfileCard>

      <ProfileCard
        description={t("profile.inviteBody")}
        title={t("profile.inviteTitle")}
      >
        <InviteLinkCard />
      </ProfileCard>

      <ProfileCard description={t("profile.accountBody")} title={t("profile.accountTitle")}>
        <AccountSettings email={user.email} onSaveEmail={handleEmailSave} />
      </ProfileCard>
    </div>
  );
}
