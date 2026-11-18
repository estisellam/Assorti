import { Ionicons } from "@expo/vector-icons";
import type { ReactNode } from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useTranslation } from "react-i18next";

import { useAccessibility } from "../../accessibility";
import { isRtlLocale } from "../../locales";
import { BrandLogo } from "./BrandLogo";
import { AccessibleText } from "./AccessibleText";
import { colors, spacing } from "../../theme";
import { MIN_TOUCH_TARGET } from "../../theme/typography";
import { useLayout } from "../../hooks/useLayout";

type ScreenHeaderProps = {
  title: string;
  subtitle?: string;
  leading?: ReactNode;
  trailing?: ReactNode;
  onBack?: () => void;
  onSettings?: () => void;
  showLogo?: boolean;
};

export function ScreenHeader({
  title,
  subtitle,
  leading,
  trailing,
  onBack,
  onSettings,
  showLogo = true,
}: ScreenHeaderProps) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const insets = useSafeAreaInsets();
  const layout = useLayout();
  const isRtl = isRtlLocale(i18n.language);

  return (
    <View
      style={[
        styles.wrap,
        {
          paddingTop: insets.top + spacing.sm,
          paddingLeft: Math.max(insets.left, layout.screenPadding),
          paddingRight: Math.max(insets.right, layout.screenPadding),
          backgroundColor: palette.background,
          borderBottomColor: palette.border,
        },
      ]}
    >
      {showLogo && layout.height >= 700 ? (
        <View style={styles.logoRow}>
          <BrandLogo size="header" />
        </View>
      ) : null}
      <View style={[styles.row, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
        {onBack ? (
          <HeaderIconButton
            icon={isRtl ? "chevron-forward" : "chevron-back"}
            label={t("common.back")}
            hint={t("accessibility.backHint")}
            onPress={onBack}
          />
        ) : null}
        {leading}
        <View style={styles.copy}>
          <AccessibleText
            variant="lg"
            weight="bold"
            numberOfLines={2}
            style={[styles.title, { textAlign: isRtl ? "right" : "left", writingDirection: isRtl ? "rtl" : "ltr" }]}
            accessibilityRole="header"
          >
            {title}
          </AccessibleText>
          {subtitle ? (
            <AccessibleText
              variant="xs"
              colorVariant="secondary"
              numberOfLines={2}
              style={[
                styles.subtitle,
                { textAlign: isRtl ? "right" : "left", writingDirection: isRtl ? "rtl" : "ltr" },
              ]}
            >
              {subtitle}
            </AccessibleText>
          ) : null}
        </View>
        {trailing}
        {onSettings ? (
          <HeaderIconButton
            icon="settings-outline"
            label={t("settings.title")}
            hint={t("more.openHint")}
            onPress={onSettings}
          />
        ) : null}
      </View>
    </View>
  );
}

function HeaderIconButton({
  icon,
  label,
  hint,
  onPress,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  label: string;
  hint: string;
  onPress: () => void;
}) {
  const { palette } = useAccessibility();
  return (
    <Pressable
      accessible
      accessibilityRole="button"
      accessibilityLabel={label}
      accessibilityHint={hint}
      hitSlop={12}
      onPress={onPress}
      style={({ pressed }) => [
        styles.iconButton,
        { borderColor: palette.border, backgroundColor: palette.surface, opacity: pressed ? 0.85 : 1 },
      ]}
    >
      <Ionicons name={icon} size={22} color={colors.blush} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: {
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.sm,
    borderBottomWidth: StyleSheet.hairlineWidth,
  },
  logoRow: {
    alignItems: "center",
    marginBottom: spacing.xs,
  },
  row: {
    alignItems: "center",
    minHeight: MIN_TOUCH_TARGET,
    gap: spacing.sm,
  },
  copy: {
    flex: 1,
    minWidth: 0,
    flexShrink: 1,
  },
  title: {},
  subtitle: {
    marginTop: 2,
  },
  iconButton: {
    width: MIN_TOUCH_TARGET,
    height: MIN_TOUCH_TARGET,
    borderRadius: MIN_TOUCH_TARGET / 2,
    alignItems: "center",
    justifyContent: "center",
  },
});
