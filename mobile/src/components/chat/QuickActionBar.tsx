import { Ionicons } from "@expo/vector-icons";
import { Pressable, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";

import { useAccessibility } from "../../accessibility";
import { getLocaleDirection } from "../../locales";
import { AccessibleText } from "../ui/AccessibleText";
import { colors, radius, spacing } from "../../theme";

export type QuickActionKey = "todayLook" | "eventLook" | "weekendLook";

type QuickActionBarProps = {
  onSelect: (prompt: string, key: QuickActionKey) => void;
  disabled?: boolean;
};

const QUICK_ACTIONS: Array<{
  key: QuickActionKey;
  icon: keyof typeof Ionicons.glyphMap;
}> = [
  { key: "todayLook", icon: "sunny-outline" },
  { key: "eventLook", icon: "sparkles-outline" },
  { key: "weekendLook", icon: "wine-outline" },
];

export function QuickActionBar({ onSelect, disabled = false }: QuickActionBarProps) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";

  return (
    <View
      style={[styles.row, { flexDirection: isRtl ? "row-reverse" : "row" }]}
      accessibilityRole="toolbar"
    >
      {QUICK_ACTIONS.map((action) => {
        const label = t(`chat.quickActions.${action.key}`);
        const subtitle = t(`chat.quickActionSubtitles.${action.key}`);
        return (
          <Pressable
            key={action.key}
            disabled={disabled}
            accessibilityRole="button"
            accessibilityLabel={label}
            accessibilityHint={t("chat.quickActionHint")}
            accessibilityState={{ disabled }}
            onPress={() => onSelect(label, action.key)}
            style={({ pressed }) => [
              styles.chip,
              {
                backgroundColor: palette.surface,
                borderColor: palette.border,
                opacity: disabled ? 0.55 : pressed ? 0.88 : 1,
              },
            ]}
          >
            <Ionicons name={action.icon} size={14} color={colors.blush} />
            <View style={styles.copy}>
              <AccessibleText
                variant="xs"
                weight="semiBold"
                style={[styles.label, { textAlign: isRtl ? "right" : "left", writingDirection: direction }]}
                numberOfLines={2}
              >
                {label}
              </AccessibleText>
              <AccessibleText
                variant="xs"
                colorVariant="secondary"
                style={[styles.label, { textAlign: isRtl ? "right" : "left", writingDirection: direction }]}
                numberOfLines={2}
              >
                {subtitle}
              </AccessibleText>
            </View>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    width: "100%",
    flexWrap: "wrap",
    alignItems: "center",
    gap: spacing.xs,
    paddingVertical: spacing.xs,
  },
  chip: {
    minHeight: 56,
    flexBasis: "48%",
    flexGrow: 1,
    maxWidth: "100%",
    flexDirection: "row",
    alignItems: "center",
    gap: 6,
    paddingHorizontal: 12,
    borderRadius: radius.pill,
    borderWidth: 1,
  },
  copy: {
    minWidth: 0,
    flexShrink: 1,
  },
  label: {
    flexShrink: 1,
  },
});
