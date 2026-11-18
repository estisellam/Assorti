import { Ionicons } from "@expo/vector-icons";
import { ScrollView, StyleSheet, Pressable, View } from "react-native";
import { useTranslation } from "react-i18next";

import type { OutfitResponse } from "../../api/types";
import { useAccessibility } from "../../accessibility";
import { AccessibleText } from "../ui/AccessibleText";
import { CachedRemoteImage } from "../ui/CachedRemoteImage";
import { colors, radius, spacing } from "../../theme";
import { garmentDisplayName, garmentInitials } from "../wardrobe/garmentName";
import { getLocaleDirection } from "../../locales";

type OutfitCardProps = {
  outfit: OutfitResponse;
  compact?: boolean;
  onPress?: (outfit: OutfitResponse) => void;
  onDelete?: (outfit: OutfitResponse) => void;
};

export function OutfitCard({ outfit, compact = false, onPress, onDelete }: OutfitCardProps) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const garments = outfit.clothing_items ?? [];
  const Container = onPress ? Pressable : View;
  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";

  return (
    <Container
      accessibilityRole={onPress ? "button" : undefined}
      accessibilityLabel={outfit.name}
      onPress={onPress ? () => onPress(outfit) : undefined}
      style={[styles.card, { borderColor: palette.border, backgroundColor: colors.cardBackground }]}
    >
      <ScrollView
        horizontal
        showsHorizontalScrollIndicator={false}
        contentContainerStyle={[styles.thumbs, { flexDirection: isRtl ? "row-reverse" : "row" }]}
      >
        {garments.length === 0 ? (
          <View style={[styles.placeholder, { backgroundColor: palette.surface }]}>
            <AccessibleText variant="xs" colorVariant="secondary">
              {t("outfits.noItems")}
            </AccessibleText>
          </View>
        ) : (
          garments.slice(0, 5).map((item, index) => {
            const name = garmentDisplayName(item, i18n.language);
            return (
              <CachedRemoteImage
                key={item.id}
                path={item.fashion_metadata?.image_variants?.thumbnail ?? item.image_url ?? item.image_path}
                alt={name}
                fallbackLabel={garmentInitials(name)}
                style={[
                  compact ? styles.thumbCompact : styles.thumb,
                  index === 0 && !compact ? styles.firstThumb : null,
                ]}
              />
            );
          })
        )}
      </ScrollView>
      <View style={[styles.header, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
        <AccessibleText
          variant={compact ? "md" : "lg"}
          weight="semiBold"
          numberOfLines={1}
          style={[styles.title, { textAlign: isRtl ? "right" : "left", writingDirection: direction }]}
        >
          {outfit.name}
        </AccessibleText>
        {onDelete ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("outfits.deleteTitle")}
            accessibilityHint={t("outfits.deleteHint")}
            onPress={() => onDelete(outfit)}
            hitSlop={8}
            style={styles.deleteButton}
          >
            <Ionicons name="trash-outline" size={18} color={colors.text.secondary} />
          </Pressable>
        ) : null}
      </View>
      {outfit.occasion || outfit.style_label ? (
        <AccessibleText
          variant="xs"
          colorVariant="secondary"
          style={[styles.meta, { textAlign: isRtl ? "right" : "left", writingDirection: direction }]}
        >
          {[outfit.style_label, outfit.occasion].filter(Boolean).join(" · ")}
        </AccessibleText>
      ) : null}
    </Container>
  );
}

const styles = StyleSheet.create({
  card: {
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: radius.card,
    padding: spacing.md,
    marginBottom: spacing.sm,
    gap: spacing.sm,
  },
  header: {
    alignItems: "center",
    justifyContent: "space-between",
    gap: spacing.sm,
  },
  title: {
    flex: 1,
  },
  deleteButton: {
    width: 40,
    height: 40,
    alignItems: "center",
    justifyContent: "center",
  },
  meta: {
    marginTop: 4,
  },
  thumbs: {
    gap: spacing.sm,
  },
  thumb: {
    width: 86,
    height: 104,
    borderRadius: radius.control,
    backgroundColor: colors.button.secondary,
  },
  firstThumb: {
    width: 104,
  },
  thumbCompact: {
    width: 64,
    height: 76,
    borderRadius: 8,
    backgroundColor: colors.button.secondary,
  },
  placeholder: {
    minWidth: 72,
    height: 56,
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.sm,
  },
});
