import { Ionicons } from "@expo/vector-icons";
import { useCallback, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { Pressable, StyleSheet, View } from "react-native";

import { outfitService, recommendationService } from "../../api";
import { ApiError } from "../../api/client";
import type { ClothingItem, GeneratedOutfitRecommendation } from "../../api/types";
import { formatInsightBullets } from "../../api/chatUtils";
import { useAccessibility } from "../../accessibility";
import { AccessibleButton } from "../ui/AccessibleButton";
import { AccessibleText } from "../ui/AccessibleText";
import { CachedRemoteImage } from "../ui/CachedRemoteImage";
import { colors } from "../../theme/colors";
import { radius, spacing } from "../../theme";
import { clothingImagePath, clothingImageUri } from "../wardrobe/garmentImage";
import { garmentLabel } from "../wardrobe/garmentLabels";
import { garmentDisplayName } from "../wardrobe/garmentName";

type OutfitRecommendationCardProps = {
  outfit: GeneratedOutfitRecommendation;
  itemsById: Record<string, ClothingItem>;
  conversationId?: string | null;
  onItemPress?: (itemId: string) => void;
  onRefine?: (prompt: string) => void;
};

export function OutfitRecommendationCard({
  outfit,
  itemsById,
  conversationId,
  onItemPress,
  onRefine,
}: OutfitRecommendationCardProps) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const [isSaving, setIsSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<"up" | "down" | "heart" | null>(null);

  const isHebrew = i18n.language === "he";
  const align = isHebrew ? "right" : "left";
  const direction = isHebrew ? "rtl" : "ltr";
  const occasionLabel = outfit.occasion ? garmentLabel(outfit.occasion, i18n.language) : "";
  const styleLabel = outfit.style_label ? garmentLabel(outfit.style_label, i18n.language) : "";

  const reasoning =
    outfit.reasoning_summary ??
    outfit.stylist_notes ??
    outfit.applied_principles?.join(". ") ??
    "";
  const reasoningBullets = formatInsightBullets(reasoning);

  const handleSave = useCallback(async () => {
    if (saved) {
      return;
    }
    setSaveMessage(null);
    setIsSaving(true);
    try {
      await outfitService.saveGeneratedOutfit(outfit, conversationId);
      setSaved(true);
      setSaveMessage(t("chat.outfit.saveSuccess"));
    } catch (error) {
      setSaveMessage(error instanceof ApiError ? error.message : t("chat.outfit.saveError"));
    } finally {
      setIsSaving(false);
    }
  }, [conversationId, outfit, saved, t]);

  const handleFeedback = useCallback(
    async (rating: "up" | "down" | "heart") => {
      setFeedback(rating);
      try {
        await recommendationService.sendFeedback({
          rating,
          conversation_id: conversationId,
          item_ids: outfit.item_ids,
        });
      } catch {
        setFeedback(null);
      }
    },
    [conversationId, outfit.item_ids],
  );

  const textStyle = useMemo(
    () => ({ textAlign: align as "left" | "right", writingDirection: direction as "rtl" | "ltr" }),
    [align, direction],
  );

  return (
    <View
      style={[
        styles.card,
        { backgroundColor: palette.surface, borderColor: palette.border, direction },
      ]}
      accessibilityRole="summary"
    >
      <View style={[styles.headerRow, { flexDirection: isHebrew ? "row-reverse" : "row" }]}>
        <View style={styles.headerCopy}>
          <AccessibleText variant="lg" weight="semiBold" accessibilityRole="header" style={[styles.title, textStyle]}>
            {outfit.name ?? t("chat.outfit.defaultTitle")}
          </AccessibleText>
          {styleLabel || occasionLabel ? (
            <AccessibleText variant="sm" colorVariant="secondary" style={[styles.meta, textStyle]}>
              {[styleLabel, occasionLabel].filter(Boolean).join(" · ")}
            </AccessibleText>
          ) : null}
        </View>
        <View style={[styles.lookBadge, { borderColor: palette.border }]}>
          <Ionicons name="sparkles-outline" size={16} color={colors.blush} />
        </View>
      </View>

      <AccessibleText variant="xs" weight="semiBold" colorVariant="secondary" style={[styles.sectionEyebrow, textStyle]}>
        {t("chat.outfit.theLook")}
      </AccessibleText>
      <View style={[styles.itemsWrap, { flexDirection: isHebrew ? "row-reverse" : "row" }]}>
        {outfit.item_ids.map((itemId) => {
          const snapshot = outfit.items?.find((entry) => entry.id === itemId);
          const item = itemsById[itemId];
          const meta = item?.fashion_metadata;
          const category =
            garmentLabel(
              (typeof meta?.subcategory === "string" && meta.subcategory) ||
                (typeof meta?.shoe_type === "string" && meta.shoe_type) ||
                (typeof meta?.bag_type === "string" && meta.bag_type) ||
                (typeof meta?.engine_bucket === "string" && meta.engine_bucket) ||
                snapshot?.category ||
                item?.category_name,
              i18n.language,
            ) ||
            t("chat.outfit.unknownCategory");
          const name = garmentDisplayName(item ?? snapshot, i18n.language);
          const imagePath = clothingImagePath(item) ?? clothingImagePath(snapshot);
          const imageUri = clothingImageUri(item) ?? clothingImageUri(snapshot);
          const alt = t("chat.outfit.itemImageAlt", { name, category });

          return (
            <Pressable
              key={itemId}
              style={styles.itemCard}
              accessible
              accessibilityLabel={`${name}, ${category}`}
              onPress={() => onItemPress?.(itemId)}
            >
              <CachedRemoteImage
                path={imagePath}
                uri={imageUri}
                alt={alt}
                fallbackLabel={name.slice(0, 2)}
                style={styles.itemImage}
              />
              <AccessibleText variant="sm" weight="medium" numberOfLines={2} style={[styles.itemName, textStyle]}>
                {name}
              </AccessibleText>
              <AccessibleText variant="xs" colorVariant="secondary" numberOfLines={1} style={textStyle}>
                {category}
              </AccessibleText>
            </Pressable>
          );
        })}
      </View>
      {reasoningBullets.length > 0 ? (
        <View style={[styles.bullets, { borderColor: palette.border }]}>
          <AccessibleText variant="xs" weight="semiBold" colorVariant="secondary" style={textStyle}>
            {t("chat.outfit.why")}
          </AccessibleText>
          {reasoningBullets.slice(0, 3).map((line) => (
            <AccessibleText key={line} variant="sm" style={[styles.reasoning, textStyle]}>
              {`• ${line}`}
            </AccessibleText>
          ))}
        </View>
      ) : null}

      <View style={styles.actions}>
        <AccessibleButton
          accessibilityLabel={saved ? t("chat.outfit.saved") : t("chat.outfit.save")}
          accessibilityHint={t("chat.outfit.saveHint")}
          onPress={() => void handleSave()}
          disabled={isSaving || saved}
          containerStyle={styles.saveButton}
        >
          <View style={styles.saveInner}>
            <Ionicons name={saved ? "checkmark" : "bookmark-outline"} size={16} color={colors.text.inverse} />
            <AccessibleText variant="sm" colorVariant="inverse" weight="semiBold">
              {isSaving ? t("chat.outfit.saving") : saved ? t("chat.outfit.saved") : t("chat.outfit.save")}
            </AccessibleText>
          </View>
        </AccessibleButton>
        {onRefine ? (
          <View style={styles.refineRow}>
            {[
              t("chat.refine.shoes"),
              t("chat.refine.top"),
              t("chat.refine.casual"),
              t("chat.refine.elegant"),
              t("chat.refine.other"),
            ].map((prompt) => (
              <Pressable
                key={prompt}
                onPress={() => onRefine(prompt)}
                accessibilityRole="button"
                accessibilityLabel={prompt}
                style={[styles.refineChip, { borderColor: palette.border, backgroundColor: palette.surface }]}
              >
                <AccessibleText variant="xs" numberOfLines={2} style={styles.refineText}>
                  {prompt}
                </AccessibleText>
              </Pressable>
            ))}
          </View>
        ) : null}
        <View style={styles.feedbackRow}>
          <FeedbackIcon
            name="thumbs-up-outline"
            active={feedback === "up"}
            label={t("chat.outfit.like")}
            onPress={() => void handleFeedback("up")}
          />
          <FeedbackIcon
            name="thumbs-down-outline"
            active={feedback === "down"}
            label={t("chat.outfit.dislike")}
            onPress={() => void handleFeedback("down")}
          />
        </View>
      </View>

      {saveMessage ? (
        <AccessibleText
          variant="xs"
          colorVariant={saveMessage === t("chat.outfit.saveSuccess") ? "success" : "error"}
          style={[styles.saveMessage, textStyle]}
        >
          {saveMessage}
        </AccessibleText>
      ) : null}
    </View>
  );
}

function FeedbackIcon({
  name,
  active,
  label,
  onPress,
}: {
  name: keyof typeof Ionicons.glyphMap;
  active: boolean;
  label: string;
  onPress: () => void;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={label}
      onPress={onPress}
      hitSlop={8}
      style={[styles.feedbackButton, active ? styles.feedbackActive : null]}
    >
      <Ionicons name={name} size={20} color={active ? colors.blush : colors.text.secondary} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: radius.card,
    padding: spacing.md,
    marginTop: spacing.sm,
    borderWidth: StyleSheet.hairlineWidth,
  },
  headerRow: {
    alignItems: "center",
    gap: 10,
  },
  headerCopy: {
    flex: 1,
    minWidth: 0,
  },
  lookBadge: {
    width: 36,
    height: 36,
    borderRadius: 18,
    borderWidth: StyleSheet.hairlineWidth,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.cardBackground,
  },
  title: {},
  meta: {
    marginTop: 6,
  },
  sectionEyebrow: {
    marginTop: 14,
  },
  bullets: {
    marginTop: 8,
    gap: 8,
    padding: 12,
    borderWidth: 1,
    borderRadius: 12,
    backgroundColor: colors.cardBackground,
  },
  reasoning: {},
  itemsWrap: {
    flexWrap: "wrap",
    gap: spacing.sm,
    paddingVertical: spacing.md,
    justifyContent: "center",
  },
  itemCard: {
    minWidth: 104,
    maxWidth: 150,
    flexGrow: 1,
    flexBasis: 112,
    alignItems: "center",
    padding: spacing.xs,
    borderRadius: radius.control,
  },
  itemImage: {
    width: "100%",
    aspectRatio: 1,
    borderRadius: radius.control,
    backgroundColor: colors.button.secondary,
  },
  itemName: {
    marginTop: 6,
    textAlign: "center",
  },
  actions: {
    gap: 10,
    marginTop: 4,
  },
  saveButton: {
    alignSelf: "stretch",
  },
  saveInner: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "center",
    gap: 8,
  },
  feedbackRow: {
    flexDirection: "row",
    justifyContent: "center",
    gap: 12,
  },
  feedbackButton: {
    minWidth: 48,
    minHeight: 48,
    borderRadius: 24,
    alignItems: "center",
    justifyContent: "center",
    borderWidth: 1,
    borderColor: colors.border,
  },
  refineRow: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 8,
    justifyContent: "center",
  },
  refineChip: {
    minHeight: 44,
    maxWidth: 150,
    paddingHorizontal: 12,
    borderRadius: radius.pill,
    borderWidth: StyleSheet.hairlineWidth,
    justifyContent: "center",
  },
  refineText: {
    textAlign: "center",
  },
  feedbackActive: {
    borderColor: colors.blush,
    backgroundColor: colors.surfaceLight,
  },
  saveMessage: {
    marginTop: 6,
  },
});
