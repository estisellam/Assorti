import { Ionicons } from "@expo/vector-icons";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Alert, Pressable, ScrollView, StyleSheet, View } from "react-native";
import * as ImagePicker from "expo-image-picker";
import { useNavigation, type CompositeNavigationProp } from "@react-navigation/native";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";

import { useAccessibility } from "../accessibility";
import { useAuth } from "../auth/AuthContext";
import { isRtlLocale } from "../locales";
import { ApiError } from "../api/client";
import type { UserProfile } from "../api/types";
import { CachedRemoteImage } from "../components/ui/CachedRemoteImage";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { AccessibleTextInput } from "../components/ui/AccessibleTextInput";
import { ScreenHeader } from "../components/ui/ScreenHeader";
import type { MainTabParamList, RootStackParamList } from "../navigation/types";
import { colors, radius, spacing } from "../theme";

type ProfileNav = CompositeNavigationProp<
  BottomTabNavigationProp<MainTabParamList, "Profile">,
  NativeStackNavigationProp<RootStackParamList>
>;

const GENDER_OPTIONS = ["Female", "Male", "Non-binary", "Prefer not to say"] as const;
const GENDER_LABEL_KEYS: Record<(typeof GENDER_OPTIONS)[number], string> = {
  Female: "profile.genderFemale",
  Male: "profile.genderMale",
  "Non-binary": "profile.genderNonBinary",
  "Prefer not to say": "profile.genderPreferNot",
};

type ProfileForm = {
  first_name: string;
  last_name: string;
  email: string;
  phone: string;
  birth_date: string;
  gender: string;
  address: string;
  city: string;
  postal_code: string;
};

function formFromUser(user: UserProfile | null): ProfileForm {
  const profile = ((user?.style_preferences as { profile?: Record<string, string> } | null)?.profile) ?? {};
  const displayName = (user?.display_name ?? "").trim();
  const [first = "", ...rest] = displayName.split(/\s+/);
  return {
    first_name: String(profile.first_name || first),
    last_name: String(profile.last_name || rest.join(" ")),
    email: user?.email ?? "",
    phone: String(profile.phone || ""),
    birth_date: String(profile.birth_date || ""),
    gender: String(profile.gender || ""),
    address: String(profile.address || ""),
    city: String(profile.city || ""),
    postal_code: String(profile.postal_code || ""),
  };
}

export default function ProfileScreen() {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const { user, logout, updateProfile, uploadAvatar, deleteAvatar, changePassword, deleteAccount } = useAuth();
  const navigation = useNavigation<ProfileNav>();
  const isRtl = isRtlLocale(i18n.language);
  const [form, setForm] = useState<ProfileForm>(() => formFromUser(user));
  const [editingProfile, setEditingProfile] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  const [isAvatarSaving, setIsAvatarSaving] = useState(false);
  const [securityOpen, setSecurityOpen] = useState(false);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [passwordMessage, setPasswordMessage] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [isChangingPassword, setIsChangingPassword] = useState(false);

  useEffect(() => {
    setForm(formFromUser(user));
  }, [user]);

  const setField = useCallback((key: keyof ProfileForm, value: string) => {
    setForm((current) => ({ ...current, [key]: value }));
  }, []);

  const handleSave = useCallback(async () => {
    setSaveError(null);
    setSaveMessage(null);
    setIsSaving(true);
    try {
      await updateProfile({
        email: form.email.trim(),
        first_name: form.first_name.trim() || t("profile.guest"),
        last_name: form.last_name.trim(),
        phone: form.phone.trim(),
        birth_date: form.birth_date.trim(),
        gender: form.gender,
        address: form.address.trim(),
        city: form.city.trim(),
        postal_code: form.postal_code.trim(),
      });
      setEditingProfile(false);
      setSaveMessage(t("profile.saveSuccess"));
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.message : t("profile.saveError"));
    } finally {
      setIsSaving(false);
    }
  }, [form, t, updateProfile]);

  const handleChangePassword = useCallback(async () => {
    setPasswordError(null);
    setPasswordMessage(null);
    if (newPassword !== confirmPassword) {
      setPasswordError(t("profile.passwordMismatch"));
      return;
    }
    setIsChangingPassword(true);
    try {
      await changePassword(currentPassword, newPassword);
      setPasswordMessage(t("profile.passwordSuccess"));
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setSecurityOpen(false);
    } catch (err) {
      setPasswordError(err instanceof ApiError ? err.message : t("profile.passwordError"));
    } finally {
      setIsChangingPassword(false);
    }
  }, [changePassword, confirmPassword, currentPassword, newPassword, t]);

  const handleAvatarUpload = useCallback(async () => {
    setSaveError(null);
    const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permission.granted) {
      setSaveError(t("profile.avatarPermission"));
      return;
    }
    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ["images"],
      allowsEditing: true,
      aspect: [1, 1],
      quality: 0.9,
    });
    if (result.canceled || !result.assets[0]) {
      return;
    }
    const asset = result.assets[0];
    const formData = new FormData();
    formData.append("image", {
      uri: asset.uri,
      name: asset.fileName || "profile.jpg",
      type: asset.mimeType || "image/jpeg",
    } as unknown as Blob);
    setIsAvatarSaving(true);
    try {
      await uploadAvatar(formData);
      setSaveMessage(t("profile.avatarSaved"));
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.message : t("profile.avatarError"));
    } finally {
      setIsAvatarSaving(false);
    }
  }, [t, uploadAvatar]);

  const handleAvatarDelete = useCallback(() => {
    Alert.alert(t("profile.removePhoto"), t("profile.removePhotoConfirm"), [
      { text: t("common.close"), style: "cancel" },
      {
        text: t("profile.removePhoto"),
        style: "destructive",
        onPress: () => {
          setIsAvatarSaving(true);
          void deleteAvatar()
            .then(() => setSaveMessage(t("profile.avatarRemoved")))
            .catch((err) => setSaveError(err instanceof ApiError ? err.message : t("profile.avatarError")))
            .finally(() => setIsAvatarSaving(false));
        },
      },
    ]);
  }, [deleteAvatar, t]);

  const openAvatarActions = useCallback(() => {
    Alert.alert(t("profile.avatarAlt"), "", [
      { text: t("profile.changePhoto"), onPress: () => void handleAvatarUpload() },
      ...(user?.avatar_url
        ? [
            {
              text: t("profile.removePhoto"),
              style: "destructive" as const,
              onPress: handleAvatarDelete,
            },
          ]
        : []),
      { text: t("common.close"), style: "cancel" },
    ]);
  }, [handleAvatarDelete, handleAvatarUpload, t, user?.avatar_url]);

  const initials = (user?.display_name ?? t("profile.guest")).slice(0, 2);
  const fields = useMemo(
    () =>
      [
        { key: "first_name", label: t("profile.firstName") },
        { key: "last_name", label: t("profile.lastName") },
        { key: "email", label: t("profile.email") },
        { key: "phone", label: t("profile.phone") },
        { key: "birth_date", label: t("profile.birthDate") },
        { key: "address", label: t("profile.address") },
        { key: "city", label: t("profile.city") },
        { key: "postal_code", label: t("profile.postalCode") },
      ] as const,
    [t],
  );

  return (
    <View style={[styles.flex, { backgroundColor: palette.background }]}>
      <ScreenHeader title={t("navigation.youTab")} onSettings={() => navigation.navigate("Settings")} />
      <ScrollView contentContainerStyle={styles.content}>
        <View style={[styles.profileCard, { backgroundColor: palette.surface }]}>
          <View style={[styles.identity, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t("profile.changePhoto")}
              onPress={openAvatarActions}
              disabled={isAvatarSaving}
              style={styles.avatarEditTarget}
            >
              <CachedRemoteImage
                path={user?.avatar_url}
                alt={t("profile.avatarAlt")}
                fallbackLabel={initials}
                style={styles.avatar}
              />
              <View style={styles.avatarBadge}>
                <Ionicons name="camera-outline" size={16} color={colors.text.inverse} />
              </View>
            </Pressable>
            <View style={styles.identityCopy}>
              <AccessibleText variant="xl" weight="bold" style={styles.localeText}>
                {user?.display_name ?? t("profile.guest")}
              </AccessibleText>
              <AccessibleText variant="sm" colorVariant="secondary" style={styles.emailText}>
                {user?.email ?? ""}
              </AccessibleText>
              <AccessibleText variant="xs" style={[styles.localeText, { color: colors.blush }]}>
                {t("profile.memberBadge")}
              </AccessibleText>
            </View>
          </View>
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("profile.editProfile")}
            accessibilityHint={t("profile.editProfileHint")}
            onPress={() => setEditingProfile((current) => !current)}
            style={[styles.secondaryButton, { borderColor: palette.border }]}
          >
            <Ionicons name="create-outline" size={18} color={colors.blush} />
            <AccessibleText variant="sm" weight="semiBold">
              {editingProfile ? t("profile.doneEditing") : t("profile.editProfile")}
            </AccessibleText>
          </Pressable>
        </View>

        {editingProfile ? (
          <View style={[styles.panel, { backgroundColor: palette.surface }]}>
            <AccessibleText variant="lg" weight="semiBold" style={styles.sectionTitle}>
              {t("profile.personalTitle")}
            </AccessibleText>
            {fields.map((field) => (
              <AccessibleTextInput
                key={field.key}
                label={field.label}
                value={form[field.key]}
                onChangeText={(value) => setField(field.key, value)}
                placeholder={field.label}
                style={[styles.input, { borderColor: palette.border }]}
              />
            ))}
            <AccessibleText variant="sm" colorVariant="secondary" style={styles.sectionTitle}>
              {t("profile.gender")}
            </AccessibleText>
            <View style={[styles.chips, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
              {GENDER_OPTIONS.map((option) => {
                const selected = form.gender === option;
                return (
                  <Pressable
                    key={option}
                    onPress={() => setField("gender", option)}
                    accessibilityRole="button"
                    accessibilityState={{ selected }}
                    style={[
                      styles.chip,
                      {
                        backgroundColor: selected ? colors.blush : palette.surface,
                        borderColor: selected ? colors.blush : palette.border,
                      },
                    ]}
                  >
                    <AccessibleText variant="sm" colorVariant={selected ? "inverse" : "primary"}>
                      {t(GENDER_LABEL_KEYS[option])}
                    </AccessibleText>
                  </Pressable>
                );
              })}
            </View>
            {saveError ? (
              <AccessibleText variant="sm" colorVariant="error" style={styles.sectionTitle}>
                {saveError}
              </AccessibleText>
            ) : null}
            {saveMessage ? (
              <AccessibleText variant="sm" colorVariant="success" style={styles.sectionTitle}>
                {saveMessage}
              </AccessibleText>
            ) : null}
            <AccessibleButton
              accessibilityLabel={t("profile.save")}
              accessibilityHint={t("profile.saveHint")}
              onPress={() => void handleSave()}
              disabled={isSaving}
            >
              <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
                {isSaving ? t("common.loading") : t("profile.save")}
              </AccessibleText>
            </AccessibleButton>
          </View>
        ) : saveMessage ? (
          <AccessibleText variant="sm" colorVariant="success" style={styles.sectionTitle}>
            {saveMessage}
          </AccessibleText>
        ) : null}

        <SectionTitle title={t("profile.appSettings")} />
        <View style={styles.list}>
          <SettingsRow
            icon="calendar-outline"
            label={t("navigation.calendarTab")}
            value={t("profile.openSection")}
            onPress={() => navigation.navigate("Calendar")}
            isRtl={isRtl}
          />
          <SettingsRow
            icon="shirt-outline"
            label={t("outfits.title")}
            onPress={() => navigation.navigate("Outfits")}
            isRtl={isRtl}
          />
          <SettingsRow
            icon="analytics-outline"
            label={t("insights.title")}
            onPress={() => navigation.navigate("Insights")}
            isRtl={isRtl}
          />
          <SettingsRow
            icon="document-text-outline"
            label={t("legal.title")}
            onPress={() => navigation.navigate("Legal")}
            isRtl={isRtl}
          />
        </View>

        <SectionTitle title={t("profile.securityTitle")} />
        <View style={styles.list}>
          <SettingsRow
            icon="key-outline"
            label={t("profile.changePassword")}
            value={securityOpen ? t("profile.doneEditing") : t("profile.openSection")}
            onPress={() => setSecurityOpen((current) => !current)}
            isRtl={isRtl}
          />
          {securityOpen ? (
            <View style={[styles.panel, { backgroundColor: palette.surface }]}>
              <AccessibleTextInput
                label={t("profile.currentPassword")}
                value={currentPassword}
                onChangeText={setCurrentPassword}
                placeholder={t("profile.currentPassword")}
                secureTextEntry
                style={[styles.input, { borderColor: palette.border }]}
              />
              <AccessibleTextInput
                label={t("profile.newPassword")}
                value={newPassword}
                onChangeText={setNewPassword}
                placeholder={t("profile.newPassword")}
                secureTextEntry
                style={[styles.input, { borderColor: palette.border }]}
              />
              <AccessibleTextInput
                label={t("profile.confirmPassword")}
                value={confirmPassword}
                onChangeText={setConfirmPassword}
                placeholder={t("profile.confirmPassword")}
                secureTextEntry
                style={[styles.input, { borderColor: palette.border }]}
              />
              {passwordError ? (
                <AccessibleText variant="sm" colorVariant="error" style={styles.sectionTitle}>
                  {passwordError}
                </AccessibleText>
              ) : null}
              {passwordMessage ? (
                <AccessibleText variant="sm" colorVariant="success" style={styles.sectionTitle}>
                  {passwordMessage}
                </AccessibleText>
              ) : null}
              <AccessibleButton
                accessibilityLabel={t("profile.changePassword")}
                accessibilityHint={t("profile.changePassword")}
                onPress={() => void handleChangePassword()}
                disabled={isChangingPassword}
              >
                <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
                  {isChangingPassword ? t("common.loading") : t("profile.changePassword")}
                </AccessibleText>
              </AccessibleButton>
            </View>
          ) : null}
          <SettingsRow
            icon="trash-outline"
            label={t("legal.deleteAccount")}
            onPress={() => {
              Alert.alert(t("legal.deleteAccount"), t("legal.deleteAccountConfirm"), [
                { text: t("common.close"), style: "cancel" },
                {
                  text: t("legal.deleteAccount"),
                  style: "destructive",
                  onPress: () => {
                    void deleteAccount().catch(() => undefined);
                  },
                },
              ]);
            }}
            destructive
            isRtl={isRtl}
          />
          <SettingsRow
            icon="log-out-outline"
            label={t("settings.logout")}
            onPress={() => void logout()}
            destructive
            isRtl={isRtl}
          />
        </View>
      </ScrollView>
    </View>
  );
}

function SectionTitle({ title }: { title: string }) {
  return (
    <AccessibleText variant="lg" weight="semiBold" style={styles.sectionTitle}>
      {title}
    </AccessibleText>
  );
}

function SettingsRow({
  icon,
  label,
  value,
  onPress,
  isRtl,
  destructive = false,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  value?: string;
  onPress: () => void;
  isRtl: boolean;
  destructive?: boolean;
}) {
  const { palette } = useAccessibility();
  const { t } = useTranslation();
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityLabel={value ? `${label}, ${value}` : label}
      accessibilityHint={t("more.openHint")}
      style={({ pressed }) => [
        styles.settingsRow,
        {
          backgroundColor: palette.surface,
          borderColor: palette.border,
          opacity: pressed ? 0.88 : 1,
          flexDirection: isRtl ? "row-reverse" : "row",
        },
      ]}
    >
      <View style={styles.rowIcon}>
        <Ionicons name={icon} size={20} color={destructive ? colors.text.error : colors.blush} />
      </View>
      <View style={styles.settingsCopy}>
        <AccessibleText
          variant="md"
          weight="medium"
          colorVariant={destructive ? "error" : "primary"}
          numberOfLines={1}
        >
          {label}
        </AccessibleText>
        {value ? (
          <AccessibleText variant="sm" colorVariant="secondary" numberOfLines={1} style={styles.valueText}>
            {value}
          </AccessibleText>
        ) : null}
      </View>
      <Ionicons
        name={isRtl ? "chevron-back" : "chevron-forward"}
        size={18}
        color={palette.text.secondary}
      />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  content: { padding: spacing.md, paddingBottom: spacing.xl * 2, gap: spacing.lg },
  profileCard: {
    borderRadius: radius.card,
    padding: spacing.lg,
    gap: spacing.md,
  },
  identity: {
    alignItems: "center",
    gap: spacing.md,
  },
  identityCopy: {
    flex: 1,
    minWidth: 0,
  },
  localeText: {},
  emailText: {
    writingDirection: "ltr",
  },
  avatar: {
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: colors.button.secondary,
  },
  avatarEditTarget: {
    width: 104,
    height: 104,
    alignItems: "center",
    justifyContent: "center",
  },
  avatarBadge: {
    position: "absolute",
    end: 4,
    bottom: 6,
    width: 30,
    height: 30,
    borderRadius: 15,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.blush,
    borderWidth: 2,
    borderColor: colors.surface,
  },
  secondaryButton: {
    minHeight: 44,
    borderWidth: 1,
    borderRadius: radius.pill,
    paddingHorizontal: spacing.md,
    alignItems: "center",
    justifyContent: "center",
    flexDirection: "row",
    gap: spacing.xs,
    alignSelf: "flex-start",
  },
  sectionTitle: {
    marginTop: spacing.xs,
  },
  panel: {
    borderRadius: radius.card,
    padding: spacing.md,
    gap: spacing.sm,
  },
  input: {
    borderWidth: 1,
    borderRadius: radius.control,
    paddingHorizontal: 14,
    paddingVertical: 12,
  },
  chips: {
    flexWrap: "wrap",
    gap: spacing.xs,
  },
  chip: {
    borderWidth: 1,
    borderRadius: radius.pill,
    paddingHorizontal: 12,
    paddingVertical: 8,
    minHeight: 40,
    justifyContent: "center",
  },
  list: { gap: spacing.sm },
  insightRow: {
    borderWidth: 1,
    borderRadius: radius.card,
    padding: spacing.md,
    gap: spacing.sm,
  },
  inlineActions: {
    flexWrap: "wrap",
    gap: spacing.sm,
  },
  inlineAction: {
    minHeight: 40,
    borderWidth: 1,
    borderRadius: radius.pill,
    paddingHorizontal: spacing.md,
    justifyContent: "center",
  },
  settingsRow: {
    minHeight: 58,
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: radius.control,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    alignItems: "center",
    gap: spacing.sm,
  },
  rowIcon: {
    width: 28,
    alignItems: "center",
  },
  settingsCopy: {
    flex: 1,
    minWidth: 0,
  },
  valueText: {
    marginTop: 2,
  },
});
