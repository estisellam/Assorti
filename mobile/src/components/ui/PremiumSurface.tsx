import { Ionicons } from "@expo/vector-icons";
import type { ReactNode } from "react";
import { Pressable, StyleSheet, View, type ViewProps, type ViewStyle } from "react-native";
import { useTranslation } from "react-i18next";

import { useAccessibility } from "../../accessibility";
import { getLocaleDirection } from "../../locales";
import { colors, radius, spacing } from "../../theme";
import { AccessibleText } from "./AccessibleText";

type PremiumCardProps = ViewProps & {
  children: ReactNode;
  style?: ViewStyle | ViewStyle[];
  subtle?: boolean;
};

export function PremiumCard({ children, style, subtle = false, ...viewProps }: PremiumCardProps) {
  const { palette } = useAccessibility();
  return (
    <View
      {...viewProps}
      style={[
        styles.card,
        {
          backgroundColor: subtle ? colors.cardBackground : palette.surface,
          borderColor: palette.border,
        },
        style,
      ]}
    >
      {children}
    </View>
  );
}

export function SectionHeader({
  title,
  actionLabel,
  onAction,
}: {
  title: string;
  actionLabel?: string;
  onAction?: () => void;
}) {
  const { i18n } = useTranslation();
  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";
  return (
    <View style={[styles.sectionHeader, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
      <AccessibleText
        variant="lg"
        weight="semiBold"
        style={{ textAlign: isRtl ? "right" : "left", writingDirection: direction }}
      >
        {title}
      </AccessibleText>
      {actionLabel && onAction ? (
        <Pressable accessibilityRole="button" onPress={onAction} hitSlop={8}>
          <AccessibleText variant="sm" weight="semiBold" style={{ color: colors.blush }}>
            {actionLabel}
          </AccessibleText>
        </Pressable>
      ) : null}
    </View>
  );
}

export function EmptyState({
  icon = "sparkles-outline",
  title,
  body,
}: {
  icon?: keyof typeof Ionicons.glyphMap;
  title: string;
  body?: string;
}) {
  const { i18n } = useTranslation();
  const direction = getLocaleDirection(i18n.language);
  return (
    <PremiumCard subtle style={styles.empty}>
      <View style={styles.emptyIcon}>
        <Ionicons name={icon} size={22} color={colors.blush} />
      </View>
      <AccessibleText variant="lg" weight="semiBold" style={{ textAlign: "center", writingDirection: direction }}>
        {title}
      </AccessibleText>
      {body ? (
        <AccessibleText variant="sm" colorVariant="secondary" style={{ textAlign: "center", writingDirection: direction }}>
          {body}
        </AccessibleText>
      ) : null}
    </PremiumCard>
  );
}

const styles = StyleSheet.create({
  card: {
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: radius.card,
    padding: spacing.md,
  },
  sectionHeader: {
    alignItems: "center",
    justifyContent: "space-between",
    gap: spacing.md,
  },
  empty: {
    alignItems: "center",
    gap: spacing.sm,
    paddingVertical: spacing.xl,
  },
  emptyIcon: {
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.surface,
  },
});
