import { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ActivityIndicator,
  Image,
  KeyboardAvoidingView,
  Modal,
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useAccessibility } from "../../accessibility";
import type { Category, ClothingItem } from "../../api/types";
import { AccessibleButton } from "../ui/AccessibleButton";
import { AccessibleText } from "../ui/AccessibleText";
import { colors, spacing } from "../../theme";
import { GarmentMetadataEditor } from "./GarmentMetadataEditor";
import { garmentDetailLineEn, garmentHeadlineEn } from "./garmentDisplay";
import { changedSnapshotKeys } from "./garmentTaxonomy";

export type AddFlowPhase =
  | "preview"
  | "uploading"
  | "analyzing"
  | "queued"
  | "review"
  | "saving"
  | "error";

type AddItemModalProps = {
  visible: boolean;
  phase: AddFlowPhase;
  imageUri: string | null;
  categories: Category[];
  analyzedItem: ClothingItem | null;
  error: string | null;
  onClose: () => void;
  onRetake: () => void;
  onContinue: () => void;
  onAddAnother: () => void;
  onLooksRight: () => void;
  onKeepAnyway: () => void;
  onSameItem: () => void;
  onChangeItem: (item: ClothingItem) => void;
};

export function AddItemModal({
  visible,
  phase,
  imageUri,
  categories,
  analyzedItem,
  error,
  onClose,
  onRetake,
  onContinue,
  onAddAnother,
  onLooksRight,
  onKeepAnyway,
  onSameItem,
  onChangeItem,
}: AddItemModalProps) {
  const { t } = useTranslation();
  const { palette } = useAccessibility();
  const insets = useSafeAreaInsets();
  const [editing, setEditing] = useState(true);
  const meta = analyzedItem?.fashion_metadata;
  const duplicateId = meta?.possible_duplicate_item_id;
  const scene = meta?.scene_type;
  const sceneBlocked = scene === "multiple_garments" || scene === "worn_outfit";
  const headline = garmentHeadlineEn(meta ?? undefined);
  const detailLine = garmentDetailLineEn(meta ?? undefined);
  const dirty = Boolean(
    analyzedItem &&
      changedSnapshotKeys(
        (analyzedItem.fashion_metadata?.initial_prediction as Record<string, unknown> | undefined) ?? null,
        analyzedItem.fashion_metadata ?? {},
      ).length,
  );

  const statusLabel =
    phase === "uploading"
      ? t("wardrobe.uploading")
      : phase === "analyzing"
        ? t("wardrobe.analyzing")
        : phase === "saving"
          ? t("wardrobe.saving")
          : null;

  return (
    <Modal visible={visible} animationType="slide" onRequestClose={onClose}>
      <View
        style={[
          styles.screen,
          {
            backgroundColor: palette.background,
            paddingTop: insets.top + 8,
            paddingBottom: insets.bottom + 12,
          },
        ]}
      >
        <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : "padding"} style={{ flex: 1 }}>
          <View style={styles.header}>
            <AccessibleText variant="lg" weight="bold" style={styles.title}>
              {t("wardrobe.addItem")}
            </AccessibleText>
            <Pressable accessibilityRole="button" accessibilityLabel={t("common.close")} onPress={onClose} hitSlop={12}>
              <AccessibleText variant="md" colorVariant="secondary">
                {t("common.close")}
              </AccessibleText>
            </Pressable>
          </View>
          <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
            {imageUri ? (
              <Image source={{ uri: imageUri }} style={styles.preview} resizeMode="cover" accessibilityLabel={t("wardrobe.previewAlt")} />
            ) : null}
            {statusLabel ? (
              <View style={styles.status}>
                <ActivityIndicator color={colors.blush} />
                <AccessibleText variant="md" style={styles.title}>
                  {statusLabel}
                </AccessibleText>
              </View>
            ) : null}
            {phase === "preview" ? (
              <>
                <AccessibleButton accessibilityLabel={t("wardrobe.continue")} accessibilityHint={t("wardrobe.continueHint")} onPress={onContinue}>
                  <AccessibleText variant="md" weight="semiBold" colorVariant="inverse">
                    {t("wardrobe.continue")}
                  </AccessibleText>
                </AccessibleButton>
                <AccessibleButton
                  variant="secondary"
                  accessibilityLabel={t("wardrobe.retake")}
                  accessibilityHint={t("wardrobe.retakeHint")}
                  onPress={onRetake}
                >
                  <AccessibleText variant="md">{t("wardrobe.retake")}</AccessibleText>
                </AccessibleButton>
              </>
            ) : null}
            {phase === "review" && analyzedItem ? (
              <>
                {sceneBlocked ? (
                  <AccessibleText variant="md" style={styles.title}>
                    {t("wardrobe.multiItemScene")}
                  </AccessibleText>
                ) : (
                  <>
                    <AccessibleText variant="lg" weight="semiBold" style={styles.title}>
                      {headline}
                    </AccessibleText>
                    {detailLine ? (
                      <AccessibleText variant="sm" colorVariant="secondary" style={styles.title}>
                        {detailLine}
                      </AccessibleText>
                    ) : null}
                    <AccessibleText variant="md">{t("wardrobe.looksRightQuestion")}</AccessibleText>
                  </>
                )}
                {duplicateId ? (
                  <AccessibleText variant="sm" colorVariant="secondary">
                    {t("wardrobe.possibleDuplicate")}
                  </AccessibleText>
                ) : null}
                {editing && !sceneBlocked ? (
                  <GarmentMetadataEditor item={analyzedItem} categories={categories} onChange={onChangeItem} />
                ) : null}
                {error ? (
                  <AccessibleText variant="sm" colorVariant="error">
                    {error}
                  </AccessibleText>
                ) : null}
                {sceneBlocked ? (
                  <AccessibleButton accessibilityLabel={t("wardrobe.retake")} accessibilityHint={t("wardrobe.retakeHint")} onPress={onRetake}>
                    <AccessibleText variant="md" weight="semiBold" colorVariant="inverse">
                      {t("wardrobe.retake")}
                    </AccessibleText>
                  </AccessibleButton>
                ) : (
                  <>
                    <AccessibleButton
                      accessibilityLabel={dirty ? t("wardrobe.saveAndConfirm") : t("wardrobe.looksRight")}
                      accessibilityHint={t("wardrobe.looksRightHint")}
                      onPress={onLooksRight}
                    >
                      <AccessibleText variant="md" weight="semiBold" colorVariant="inverse">
                        {dirty ? t("wardrobe.saveAndConfirm") : t("wardrobe.looksRight")}
                      </AccessibleText>
                    </AccessibleButton>
                    <AccessibleButton
                      variant="secondary"
                      accessibilityLabel={editing ? t("wardrobe.hideDetails") : t("wardrobe.editDetails")}
                      accessibilityHint={t("wardrobe.editDetailsHint")}
                      onPress={() => setEditing((current) => !current)}
                    >
                      <AccessibleText variant="md">{editing ? t("wardrobe.hideDetails") : t("wardrobe.editDetails")}</AccessibleText>
                    </AccessibleButton>
                    {duplicateId ? (
                      <>
                        <Pressable onPress={onSameItem} style={styles.link}>
                          <AccessibleText variant="sm">{t("wardrobe.sameItem")}</AccessibleText>
                        </Pressable>
                        <Pressable onPress={onKeepAnyway} style={styles.link}>
                          <AccessibleText variant="sm">{t("wardrobe.keepAnyway")}</AccessibleText>
                        </Pressable>
                      </>
                    ) : null}
                  </>
                )}
              </>
            ) : null}
            {phase === "queued" ? (
              <>
                <AccessibleText variant="lg" weight="semiBold" style={styles.title}>
                  {t("wardrobe.analysisQueuedTitle")}
                </AccessibleText>
                <AccessibleText variant="md" colorVariant="secondary" style={styles.title}>
                  {t("wardrobe.analysisQueuedBody")}
                </AccessibleText>
                <AccessibleButton accessibilityLabel={t("wardrobe.addAnotherItem")} accessibilityHint={t("wardrobe.addAnotherItemHint")} onPress={onAddAnother}>
                  <AccessibleText variant="md" weight="semiBold" colorVariant="inverse">
                    {t("wardrobe.addAnotherItem")}
                  </AccessibleText>
                </AccessibleButton>
                <AccessibleButton variant="secondary" accessibilityLabel={t("wardrobe.returnToWardrobe")} accessibilityHint={t("wardrobe.returnToWardrobeHint")} onPress={onClose}>
                  <AccessibleText variant="md">{t("wardrobe.returnToWardrobe")}</AccessibleText>
                </AccessibleButton>
              </>
            ) : null}
            {phase === "error" ? (
              <>
                <AccessibleText variant="sm" colorVariant="error">
                  {error}
                </AccessibleText>
                <AccessibleButton accessibilityLabel={t("wardrobe.continue")} accessibilityHint={t("wardrobe.continueHint")} onPress={onContinue}>
                  <AccessibleText variant="md" colorVariant="inverse">
                    {t("wardrobe.continue")}
                  </AccessibleText>
                </AccessibleButton>
              </>
            ) : null}
          </ScrollView>
        </KeyboardAvoidingView>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  screen: { flex: 1 },
  header: {
    flexDirection: "row-reverse",
    alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: spacing.md,
    paddingBottom: spacing.sm,
  },
  title: { textAlign: "right" },
  body: { paddingHorizontal: spacing.md, paddingBottom: spacing.xl, gap: spacing.sm },
  preview: {
    width: "100%",
    aspectRatio: 1,
    borderRadius: 16,
    overflow: "hidden",
    backgroundColor: colors.surfaceLight,
  },
  status: { flexDirection: "row-reverse", alignItems: "center", gap: 12, minHeight: 48 },
  chips: { flexDirection: "row-reverse", flexWrap: "wrap", gap: 8 },
  link: { minHeight: 44, justifyContent: "center", alignItems: "flex-end" },
});
