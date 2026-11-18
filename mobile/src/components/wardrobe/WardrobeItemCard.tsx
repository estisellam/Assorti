import { Ionicons } from "@expo/vector-icons";
import { useTranslation } from "react-i18next";
import { Pressable, StyleSheet, View } from "react-native";

import { getApiBaseUrl, resolveMediaUrl } from "../../api/config";
import { AccessibleText } from "../ui/AccessibleText";
import { CachedRemoteImage } from "../ui/CachedRemoteImage";
import { getLocaleDirection } from "../../locales";
import type { ClothingItem } from "../../api/types";
import { colors } from "../../theme/colors";
import { categoryTranslationKey } from "./categoryLabels";
import { garmentDisplayName, garmentInitials } from "./garmentName";
import { garmentLabel } from "./garmentLabels";

type WardrobeItemCardProps = {
  item: ClothingItem;
  onPress?: (item: ClothingItem) => void;
  onDelete?: (item: ClothingItem) => void;
};

export function WardrobeItemCard({ item, onPress, onDelete }: WardrobeItemCardProps) {
  const { t, i18n } = useTranslation();
  const direction = getLocaleDirection(i18n.language);
  const textAlign = direction === "rtl" ? "right" : "left";
  const imagePath =
    item.fashion_metadata?.image_variants?.thumbnail ?? item.image_url ?? item.image_path;
  const imageUri = resolveMediaUrl(imagePath, getApiBaseUrl());
  const categoryKey = categoryTranslationKey(item.category_name);
  const categoryLabel = categoryKey ? t(categoryKey) : item.category_name;
  const colorLabel = item.color ? garmentLabel(item.color, i18n.language) : "";
  const status = item.analysis_status ?? "";
  const showStatus = ["queued", "analyzing", "pending_review", "failed"].includes(status);
  const canShowClassification = ["pending_review", "scene_review", "confirmed"].includes(status);
  const naturalName = garmentDisplayName(item, i18n.language);
  const displayName = canShowClassification ? naturalName : t(`wardrobe.status.${status}`, { defaultValue: t("wardrobe.status.pending") });
  const detail = canShowClassification ? [categoryLabel, colorLabel].filter(Boolean).join(" · ") : "";
  const alt = canShowClassification
    ? t("chat.outfit.itemImageAlt", { name: naturalName, category: categoryLabel })
    : t("wardrobe.previewAlt");

  return (
    <Pressable
      style={styles.card}
      accessibilityRole="button"
      accessibilityLabel={displayName}
      onPress={() => onPress?.(item)}
    >
      <View style={styles.imageWrap}>
        <CachedRemoteImage
          path={imagePath}
          uri={imageUri}
          alt={alt}
          fallbackLabel={canShowClassification ? garmentInitials(naturalName) : ""}
          style={styles.image}
        />
        {onDelete ? (
          <Pressable
            accessibilityRole="button"
            accessibilityLabel={t("wardrobe.deleteItem")}
            onPress={(event) => {
              event.stopPropagation();
              onDelete(item);
            }}
            style={styles.deleteButton}
          >
            <Ionicons name="trash-outline" size={16} color={colors.text.inverse} />
          </Pressable>
        ) : null}
        {showStatus ? (
          <View style={styles.statusPill}>
            <AccessibleText variant="xs" colorVariant="inverse" numberOfLines={1} style={styles.statusText}>
              {t(`wardrobe.status.${status}`, { defaultValue: status })}
            </AccessibleText>
          </View>
        ) : null}
      </View>
      <AccessibleText
        variant="sm"
        weight="medium"
        numberOfLines={2}
        style={[styles.name, { textAlign, writingDirection: direction }]}
      >
        {displayName}
      </AccessibleText>
      {detail ? (
        <AccessibleText
          variant="xs"
          colorVariant="secondary"
          numberOfLines={1}
          style={[styles.name, { textAlign, writingDirection: direction }]}
        >
          {detail}
        </AccessibleText>
      ) : null}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    flex: 1,
    backgroundColor: colors.surface,
    borderRadius: 18,
    padding: 8,
    margin: 6,
    overflow: "hidden",
  },
  imageWrap: {
    width: "100%",
    aspectRatio: 3 / 4,
    borderRadius: 8,
    overflow: "hidden",
    marginBottom: 8,
    backgroundColor: colors.surfaceLight,
  },
  image: {
    width: "100%",
    height: "100%",
  },
  deleteButton: {
    position: "absolute",
    top: 6,
    start: 6,
    width: 44,
    height: 44,
    borderRadius: 22,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "rgba(15,15,16,0.72)",
  },
  statusPill: {
    position: "absolute",
    start: 6,
    bottom: 6,
    maxWidth: "88%",
    borderRadius: 12,
    paddingHorizontal: 8,
    paddingVertical: 4,
    backgroundColor: "rgba(15,15,16,0.72)",
  },
  statusText: {
    textAlign: "center",
    writingDirection: "ltr",
  },
  name: {
    minHeight: 18,
  },
});
