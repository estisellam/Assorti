import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Alert, Pressable, ScrollView, StyleSheet, View } from "react-native";
import { useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";

import { useAccessibility } from "../accessibility";
import { wardrobeService } from "../api";
import { ApiError } from "../api/client";
import type { Category, ClothingItem } from "../api/types";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { CachedRemoteImage } from "../components/ui/CachedRemoteImage";
import { categoryTranslationKey } from "../components/wardrobe/categoryLabels";
import { GarmentMetadataEditor } from "../components/wardrobe/GarmentMetadataEditor";
import { garmentLabel } from "../components/wardrobe/garmentLabels";
import { garmentDisplayName, garmentInitials } from "../components/wardrobe/garmentName";
import { PremiumCard } from "../components/ui/PremiumSurface";
import { getLocaleDirection } from "../locales";
import type { RootStackParamList } from "../navigation/types";
import { colors, radius, spacing } from "../theme";
import { useLayout } from "../hooks/useLayout";

type ClothingDetailScreenProps = {
  itemId: string;
};

export default function ClothingDetailScreen({ itemId }: ClothingDetailScreenProps) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const layout = useLayout();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const [item, setItem] = useState<ClothingItem | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [editing, setEditing] = useState(false);

  const load = useCallback(async () => {
    const [next, categoryResponse] = await Promise.all([
      wardrobeService.getItem(itemId),
      wardrobeService.listCategories(),
    ]);
    setItem(next);
    setCategories(categoryResponse.items);
  }, [itemId]);

  useEffect(() => {
    void load().catch((err) => {
      setError(err instanceof ApiError ? err.message : t("wardrobe.loadError"));
    });
  }, [load, t]);

  useEffect(() => {
    if (item?.review_needed) {
      setEditing(true);
    }
  }, [item?.id, item?.review_needed]);

  if (!item && !error) {
    return <ActivityIndicator style={styles.loader} color={colors.blush} />;
  }
  if (error || !item) {
    return (
      <AccessibleText variant="md" colorVariant="error" style={styles.body}>
        {error}
      </AccessibleText>
    );
  }

  const meta = item.fashion_metadata;
  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";
  const textAlign = isRtl ? "right" : "left";
  const imagePath = item.image_url ?? item.image_path;
  const status = item.analysis_status ?? "pending";
  const canShowClassification = ["pending_review", "scene_review", "confirmed"].includes(status);
  const canEditMetadata = canShowClassification && Boolean(meta);
  const naturalName = garmentDisplayName(item, i18n.language);
  const title = canShowClassification
    ? naturalName
    : t(`wardrobe.status.${status}`, { defaultValue: t("wardrobe.status.pending") });
  const categorySummary = canShowClassification
    ? (() => {
        const key = categoryTranslationKey(item.category_name);
        const category = key ? t(key) : item.category_name;
        const color = item.color ? garmentLabel(item.color, i18n.language) : "";
        return [category, color, item.brand].filter(Boolean).join(" · ");
      })()
    : "";

  return (
    <View style={[styles.safe, { backgroundColor: palette.background }]}>
      <ScrollView contentContainerStyle={[styles.body, { paddingHorizontal: layout.screenPadding, maxWidth: layout.formMaxWidth, alignSelf: "center", width: "100%" }]}>
      <View style={styles.heroWrap}>
        <CachedRemoteImage
          path={imagePath}
          alt={canShowClassification ? naturalName : t("wardrobe.previewAlt")}
          fallbackLabel={canShowClassification ? garmentInitials(naturalName) : ""}
          style={styles.hero}
        />
      </View>
      <AccessibleText variant="display" weight="bold" style={[styles.title, { textAlign, writingDirection: direction }]}>
        {title}
      </AccessibleText>
      {categorySummary ? (
        <AccessibleText variant="sm" colorVariant="secondary" style={{ textAlign, writingDirection: direction }}>
          {categorySummary}
        </AccessibleText>
      ) : null}
      {item.analysis_status ? (
        <AccessibleText variant="xs" colorVariant="secondary">
          {t(`wardrobe.status.${item.analysis_status}`, { defaultValue: item.analysis_status })}
        </AccessibleText>
      ) : null}
      {canShowClassification && (meta?.primary_color || meta?.material || meta?.subcategory) ? (
        <PremiumCard style={styles.metaCard}>
          <AccessibleText variant="sm" weight="semiBold" style={{ textAlign, writingDirection: direction }}>
            {t("wardrobe.styleFacts")}
          </AccessibleText>
          {[meta.subcategory, meta.primary_color, meta.material, meta.pattern]
            .filter(Boolean)
            .map((value) => (
              <AccessibleText key={String(value)} variant="sm" style={{ textAlign, writingDirection: direction }}>
                {garmentLabel(String(value), i18n.language)}
              </AccessibleText>
            ))}
        </PremiumCard>
      ) : null}
      <AccessibleText variant="xs" colorVariant="secondary">
        {t("wardrobe.analysisStatus")}: {t(`wardrobe.status.${item.analysis_status}`, { defaultValue: item.analysis_status })}
      </AccessibleText>
      {editing && canEditMetadata ? (
        <>
          <GarmentMetadataEditor item={item} categories={categories} advanced onChange={setItem} />
          <AccessibleButton
            accessibilityLabel={t("wardrobe.saveItem")}
            accessibilityHint={t("wardrobe.saveItemHint")}
            onPress={() => {
              void wardrobeService
                .updateItem(item.id, {
                  name: item.name,
                  category_id: item.category_id,
                  color: item.color ?? item.fashion_metadata?.primary_color,
                })
                .then(() => wardrobeService.confirmFashionMetadata(item.id, item.fashion_metadata ?? {}))
                .then((next) => {
                  setItem(next);
                  setEditing(false);
                })
                .catch(() => setError(t("wardrobe.saveError")));
            }}
          >
            <AccessibleText variant="md" colorVariant="inverse">
              {t("wardrobe.saveItem")}
            </AccessibleText>
          </AccessibleButton>
        </>
      ) : canShowClassification ? (
        <Pressable onPress={() => setEditing(true)} style={styles.rowButton}>
          <AccessibleText variant="md">{t("wardrobe.editItem")}</AccessibleText>
        </Pressable>
      ) : null}
      {status === "failed" ? (
        <AccessibleText variant="sm" colorVariant="secondary">
          {t("wardrobe.imageProcessError")}
        </AccessibleText>
      ) : null}
      <AccessibleButton
        accessibilityLabel={t("wardrobe.useInLook")}
        accessibilityHint={t("wardrobe.useInLookHint")}
        onPress={() =>
          navigation.navigate("Tabs", {
            screen: "Chat",
            params: {
              initialPrompt: t("wardrobe.useInLookPrompt", { name: naturalName }),
              mustIncludeItemIds: [item.id],
            },
          })
        }
      >
        <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
          {t("wardrobe.useInLook")}
        </AccessibleText>
      </AccessibleButton>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("wardrobe.favorite")}
        onPress={() => {
          void wardrobeService
            .updateItem(item.id, { is_favorite: !item.is_favorite })
            .then(setItem)
            .catch(() => setError(t("wardrobe.saveError")));
        }}
        style={styles.rowButton}
      >
        <AccessibleText variant="md">{item.is_favorite ? t("wardrobe.unfavorite") : t("wardrobe.favorite")}</AccessibleText>
      </Pressable>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("wardrobe.reanalyze")}
        disabled={busy}
        onPress={() => {
          setBusy(true);
          void wardrobeService
            .reanalyze(item.id)
            .then(setItem)
            .catch(() => setError(t("wardrobe.reanalyzeError")))
            .finally(() => setBusy(false));
        }}
        style={styles.rowButton}
      >
        <AccessibleText variant="md">{t("wardrobe.reanalyze")}</AccessibleText>
      </Pressable>
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("wardrobe.deleteItem")}
        onPress={() => {
          Alert.alert(t("wardrobe.deleteTitle"), t("wardrobe.deleteMessage"), [
            { text: t("wardrobe.cancel"), style: "cancel" },
          {
            text: t("wardrobe.deleteConfirm"),
            style: "destructive",
            onPress: () => {
              if (busy) {
                return;
              }
              setBusy(true);
              void wardrobeService
                .deleteItem(item.id)
                .then(() => navigation.goBack())
                .catch((err) => {
                  setBusy(false);
                  setError(err instanceof ApiError ? err.message : t("wardrobe.deleteError"));
                });
            },
          },
          ]);
        }}
        style={styles.rowButton}
      >
        <AccessibleText variant="md" colorVariant="error">
          {t("wardrobe.deleteItem")}
        </AccessibleText>
      </Pressable>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  loader: { marginTop: spacing.xl },
  body: { paddingBottom: spacing.xl, gap: spacing.md },
  hero: {
    width: "100%",
    maxHeight: 420,
    aspectRatio: 3 / 4,
    borderRadius: radius.card,
    backgroundColor: colors.surface,
  },
  heroWrap: {
    borderRadius: radius.card,
    overflow: "hidden",
    backgroundColor: colors.surface,
  },
  title: {},
  metaCard: {
    gap: spacing.xs,
  },
  rowButton: {
    minHeight: 48,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.control,
    paddingHorizontal: spacing.md,
    justifyContent: "center",
    alignItems: "flex-end",
    backgroundColor: colors.cardBackground,
  },
});
