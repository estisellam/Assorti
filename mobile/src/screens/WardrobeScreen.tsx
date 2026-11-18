import { Ionicons } from "@expo/vector-icons";
import * as ImagePicker from "expo-image-picker";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ActivityIndicator,
  Alert,
  FlatList,
  Modal,
  Pressable,
  RefreshControl,
  StyleSheet,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";
import { useLayout } from "../hooks/useLayout";
import type { MainTabParamList, RootStackParamList } from "../navigation/types";

import { useAccessibility } from "../accessibility";
import { wardrobeService } from "../api";
import { buildClothingImageFormData } from "../api/clothingImageForm";
import type { Category, ClothingItem } from "../api/types";
import { ApiError } from "../api/client";
import { logGarmentUpload, shouldDeleteTemporaryItem, type AddClothingStage } from "./addClothingCleanup";
import { AddItemModal } from "../components/wardrobe/AddItemModal";
import { CategoryTabs } from "../components/wardrobe/CategoryTabs";
import { WardrobeItemCard } from "../components/wardrobe/WardrobeItemCard";
import { AccessibleText } from "../components/ui/AccessibleText";
import { FeedbackToast } from "../components/ui/FeedbackToast";
import { ScreenHeader } from "../components/ui/ScreenHeader";
import { colors, spacing } from "../theme";

export default function WardrobeScreen() {
  const { t } = useTranslation();
  const { palette } = useAccessibility();
  const insets = useSafeAreaInsets();
  const layout = useLayout();
  const route = useRoute<RouteProp<MainTabParamList, "Wardrobe">>();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const [items, setItems] = useState<ClothingItem[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [selectedCategoryId, setSelectedCategoryId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sourceSheetVisible, setSourceSheetVisible] = useState(false);
  const [pendingImageUri, setPendingImageUri] = useState<string | null>(null);
  const [addPhase, setAddPhase] = useState<"preview" | "uploading" | "analyzing" | "queued" | "review" | "saving" | "error">("preview");
  const [analyzedItem, setAnalyzedItem] = useState<ClothingItem | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [pendingMime, setPendingMime] = useState("image/jpeg");
  const [pendingFileName, setPendingFileName] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [formVisible, setFormVisible] = useState(false);

  const loadData = useCallback(async (categoryId?: string | null) => {
    setError(null);
    const [itemsResponse, categoriesResponse] = await Promise.all([
      wardrobeService.listItems(categoryId ?? undefined),
      wardrobeService.listCategories(),
    ]);
    setItems(itemsResponse.items);
    setCategories(categoriesResponse.items);
  }, []);

  useEffect(() => {
    (async () => {
      setIsLoading(true);
      try {
        await loadData(null);
      } catch (err) {
        setError(err instanceof ApiError ? err.message : t("wardrobe.loadError"));
      } finally {
        setIsLoading(false);
      }
    })();
  }, [loadData, t]);

  useFocusEffect(
    useCallback(() => {
      void loadData(selectedCategoryId).catch((err) => {
        setError(err instanceof ApiError ? err.message : t("wardrobe.loadError"));
      });
    }, [loadData, selectedCategoryId, t]),
  );

  useEffect(() => {
    if (route.params?.openAdd) {
      setSourceSheetVisible(true);
    }
  }, [route.params?.openAdd]);

  useEffect(() => {
    const hasBackgroundAnalysis = items.some((item) =>
      ["queued", "analyzing"].includes(String(item.analysis_status ?? "")),
    );
    if (!hasBackgroundAnalysis) {
      return;
    }
    const timer = setInterval(() => {
      void loadData(selectedCategoryId).catch(() => undefined);
    }, 5000);
    return () => clearInterval(timer);
  }, [items, loadData, selectedCategoryId]);

  const onRefresh = useCallback(async () => {
    setIsRefreshing(true);
    try {
      await loadData(selectedCategoryId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("wardrobe.loadError"));
    } finally {
      setIsRefreshing(false);
    }
  }, [loadData, selectedCategoryId, t]);

  const onSelectCategory = useCallback(async (categoryId: string | null) => {
    setSelectedCategoryId(categoryId);
    setIsLoading(true);
    try {
      await loadData(categoryId);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("wardrobe.loadError"));
    } finally {
      setIsLoading(false);
    }
  }, [loadData, t]);

  const tabCategories = useMemo(
    () => [
      { id: null, name: t("wardrobe.allCategories"), slug: "all" },
      ...categories.map((c) => ({ id: c.id, name: c.name, slug: c.slug })),
    ],
    [categories, t],
  );

  const openPicker = useCallback(
    async (source: "camera" | "library") => {
      setSourceSheetVisible(false);
      if (source === "camera") {
        const permission = await ImagePicker.requestCameraPermissionsAsync();
        if (!permission.granted) {
          setError(t("wardrobe.cameraDenied"));
          return;
        }
        const result = await ImagePicker.launchCameraAsync({
          mediaTypes: ["images"],
          quality: 0.85,
        });
        if (result.canceled || !result.assets[0]?.uri) {
          return;
        }
        setPendingImageUri(result.assets[0].uri);
        setPendingMime(result.assets[0].mimeType ?? "image/jpeg");
        setPendingFileName(result.assets[0].fileName ?? null);
        setSaveError(null);
        setAnalyzedItem(null);
        setAddPhase("preview");
        setFormVisible(true);
        return;
      }
      const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!permission.granted) {
        setError(t("wardrobe.libraryDenied"));
        return;
      }
      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ["images"],
        quality: 0.85,
      });
      if (result.canceled || !result.assets[0]?.uri) {
        return;
      }
      setPendingImageUri(result.assets[0].uri);
      setPendingMime(result.assets[0].mimeType ?? "image/jpeg");
      setPendingFileName(result.assets[0].fileName ?? null);
      setSaveError(null);
      setAnalyzedItem(null);
      setAddPhase("preview");
      setFormVisible(true);
    },
    [t],
  );

  const closeForm = useCallback(() => {
    setFormVisible(false);
    setPendingImageUri(null);
    setAnalyzedItem(null);
    setSaveError(null);
    setAddPhase("preview");
  }, []);

  const continueUpload = useCallback(async () => {
    if (!pendingImageUri) {
      return;
    }
    if (addPhase === "uploading" || addPhase === "analyzing" || addPhase === "saving") {
      return;
    }
    const fallbackCategory = categories[0]?.id;
    if (!fallbackCategory) {
      setSaveError(t("wardrobe.addError"));
      setAddPhase("error");
      return;
    }
    setAddPhase("uploading");
    setSaveError(null);
    let createdId: string | null = null;
    let uploadHttpOk = false;
    let stage: AddClothingStage = "create";
    let cleanupIssued = false;
    const cleanupTemporaryItemOnce = async () => {
      if (
        shouldDeleteTemporaryItem({
          createdId,
          uploadHttpOk,
          stage,
          cleanupIssued,
        })
      ) {
        cleanupIssued = true;
        await wardrobeService.deleteItem(createdId as string).catch(() => undefined);
      }
    };
    try {
      const created = await wardrobeService.createItem({
        name: t("wardrobe.placeholderName"),
        category_id: fallbackCategory,
      });
      createdId = created.id;
      logGarmentUpload("create_ok", `item=${created.id}`);
      setAddPhase("uploading");
      const formData = await buildClothingImageFormData({
        uri: pendingImageUri,
        mimeType: pendingMime,
        fileName: pendingFileName,
      });
      stage = "upload_transport";
      logGarmentUpload("upload_start");
      try {
        const uploaded = await wardrobeService.uploadItemImage(created.id, formData);
        uploadHttpOk = true;
        stage = "upload_http_ok";
        logGarmentUpload("upload_http_ok", "status=200");
        stage = "response_parsed";
        logGarmentUpload("response_parsed");
        stage = "review_state";
        if (uploaded.analysis_failed || uploaded.analysis_status === "failed") {
          logGarmentUpload("stage=image_decode", "error=preprocessing");
          setSaveError(t("wardrobe.imageProcessError"));
          setAddPhase("error");
          return;
        }
        setItems((current) => [uploaded, ...current.filter((entry) => entry.id !== uploaded.id)]);
        setAnalyzedItem(uploaded);
        if (uploaded.analysis_status === "pending_review" && uploaded.fashion_metadata) {
          setAddPhase("review");
          logGarmentUpload("review_state_ready");
          logGarmentUpload("review_opened");
        } else {
          setAddPhase("queued");
          setToast(t("wardrobe.analysisQueuedToast"));
          logGarmentUpload("analysis_queued");
        }
      } catch (uploadError) {
        if (uploadError instanceof ApiError && uploadError.uploadHttpOk) {
          uploadHttpOk = true;
          stage = "response_parsed";
        }
        if (!uploadHttpOk) {
          logGarmentUpload("stage=upload_transport", "error=transport");
        } else {
          const message = uploadError instanceof Error ? uploadError.message : "review";
          logGarmentUpload("stage=response_parsed", `error=${message}`);
        }
        throw uploadError;
      }
    } catch (err) {
      await cleanupTemporaryItemOnce();
      if (uploadHttpOk || (err instanceof ApiError && err.uploadHttpOk)) {
        setSaveError(t("wardrobe.reviewOpenError"));
      } else {
        setSaveError(err instanceof ApiError ? err.message : t("wardrobe.addError"));
      }
      setAddPhase("error");
    }
  }, [addPhase, categories, pendingFileName, pendingImageUri, pendingMime, t]);

  const confirmAnalyzed = useCallback(async () => {
    if (!analyzedItem) {
      return;
    }
    if (addPhase === "saving") {
      return;
    }
    setAddPhase("saving");
    try {
      const meta = analyzedItem.fashion_metadata ?? {};
      await wardrobeService.updateItem(analyzedItem.id, {
        category_id: analyzedItem.category_id,
        name: analyzedItem.name,
        color: analyzedItem.fashion_metadata?.primary_color ?? analyzedItem.color,
      });
      await wardrobeService.confirmFashionMetadata(analyzedItem.id, meta);
      closeForm();
      setToast(t("wardrobe.addSuccess"));
      await loadData(selectedCategoryId);
    } catch (err) {
      setSaveError(err instanceof ApiError ? err.message : t("wardrobe.addError"));
      setAddPhase("review");
    }
  }, [addPhase, analyzedItem, closeForm, loadData, selectedCategoryId, t]);

  const discardDuplicate = useCallback(async () => {
    if (analyzedItem) {
      await wardrobeService.deleteItem(analyzedItem.id).catch(() => undefined);
    }
    closeForm();
  }, [analyzedItem, closeForm]);

  const confirmDelete = useCallback(
    (item: ClothingItem) => {
      Alert.alert(t("wardrobe.deleteTitle"), t("wardrobe.deleteMessage"), [
        { text: t("wardrobe.cancel"), style: "cancel" },
        {
          text: t("wardrobe.deleteConfirm"),
          style: "destructive",
          onPress: () => {
            void (async () => {
              try {
                await wardrobeService.deleteItem(item.id);
                setItems((current) => current.filter((entry) => entry.id !== item.id));
                setToast(t("wardrobe.deleteSuccess"));
              } catch (err) {
                setError(err instanceof ApiError ? err.message : t("wardrobe.deleteError"));
              }
            })();
          },
        },
      ]);
    },
    [t],
  );

  const empty = items.length === 0;

  return (
    <View style={[styles.safe, { backgroundColor: palette.background }]}>
      <ScreenHeader title={t("wardrobe.title")} />
      <CategoryTabs
        categories={tabCategories}
        selectedId={selectedCategoryId}
        onSelect={onSelectCategory}
      />
      {isLoading ? (
        <View style={styles.centered}>
          <ActivityIndicator size="large" color={colors.button.primary} />
        </View>
      ) : error ? (
        <AccessibleText variant="md" colorVariant="error" style={styles.error}>
          {error}
        </AccessibleText>
      ) : (
        <FlatList
          data={items}
          key={`wardrobe-${layout.wardrobeColumns}`}
          numColumns={layout.wardrobeColumns}
          keyExtractor={(item) => item.id}
          renderItem={({ item }) => (
            <WardrobeItemCard
              item={item}
              onPress={() => navigation.navigate("ClothingDetail", { itemId: item.id })}
              onDelete={() => confirmDelete(item)}
            />
          )}
          columnWrapperStyle={layout.wardrobeColumns > 1 ? styles.columns : undefined}
          contentContainerStyle={[styles.listContent, { maxWidth: layout.contentMaxWidth, width: "100%", alignSelf: "center" }, empty ? styles.listEmpty : null]}
          refreshControl={<RefreshControl refreshing={isRefreshing} onRefresh={onRefresh} />}
          ListEmptyComponent={
            <View style={styles.emptyWrap}>
              <AccessibleText variant="md" colorVariant="secondary" style={styles.empty}>
                {t("wardrobe.empty")}
              </AccessibleText>
            </View>
          }
        />
      )}
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={t("wardrobe.addItem")}
        accessibilityHint={t("wardrobe.addItemHint")}
        onPress={() => setSourceSheetVisible(true)}
        style={[
          styles.fab,
          {
            bottom: insets.bottom + 16,
            backgroundColor: palette.button.primary,
          },
        ]}
      >
        <Ionicons name="add" size={20} color={colors.text.inverse} />
        <AccessibleText variant="sm" weight="semiBold" colorVariant="inverse">
          {t("wardrobe.addItem")}
        </AccessibleText>
      </Pressable>
      {toast ? <FeedbackToast message={toast} onDismiss={() => setToast(null)} /> : null}
      <Modal
        visible={sourceSheetVisible}
        transparent
        animationType="fade"
        onRequestClose={() => setSourceSheetVisible(false)}
      >
        <Pressable style={styles.sheetBackdrop} onPress={() => setSourceSheetVisible(false)}>
          <Pressable
            style={[styles.sheet, { backgroundColor: palette.surface, paddingBottom: insets.bottom + 16 }]}
            onPress={() => undefined}
          >
            <AccessibleText variant="md" weight="semiBold" style={styles.sheetTitle}>
              {t("wardrobe.addItem")}
            </AccessibleText>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t("wardrobe.takePhoto")}
              onPress={() => openPicker("camera")}
              style={styles.sheetRow}
            >
              <AccessibleText variant="md">{t("wardrobe.takePhoto")}</AccessibleText>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t("wardrobe.chooseGallery")}
              onPress={() => openPicker("library")}
              style={styles.sheetRow}
            >
              <AccessibleText variant="md">{t("wardrobe.chooseGallery")}</AccessibleText>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={t("wardrobe.cancel")}
              onPress={() => setSourceSheetVisible(false)}
              style={styles.sheetRow}
            >
              <AccessibleText variant="md" colorVariant="secondary">
                {t("wardrobe.cancel")}
              </AccessibleText>
            </Pressable>
          </Pressable>
        </Pressable>
      </Modal>
      <AddItemModal
        key={pendingImageUri ?? "closed"}
        visible={formVisible}
        phase={addPhase}
        imageUri={pendingImageUri}
        categories={categories}
        analyzedItem={analyzedItem}
        error={saveError}
        onClose={closeForm}
        onRetake={() => {
          setFormVisible(false);
          setSourceSheetVisible(true);
        }}
        onContinue={() => void continueUpload()}
        onAddAnother={() => {
          closeForm();
          setSourceSheetVisible(true);
        }}
        onLooksRight={() => void confirmAnalyzed()}
        onKeepAnyway={() => void confirmAnalyzed()}
        onSameItem={() => void discardDuplicate()}
        onChangeItem={setAnalyzedItem}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.background,
  },
  listContent: {
    paddingHorizontal: 10,
    paddingBottom: 96,
    flexGrow: 1,
  },
  listEmpty: {
    justifyContent: "center",
  },
  columns: {
    flexDirection: "row-reverse",
  },
  centered: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
  },
  error: {
    padding: 16,
    textAlign: "right",
  },
  emptyWrap: {
    flexGrow: 1,
    justifyContent: "center",
    alignItems: "center",
  },
  empty: {
    padding: 24,
    textAlign: "center",
  },
  fab: {
    position: "absolute",
    end: spacing.md,
    flexDirection: "row-reverse",
    alignItems: "center",
    gap: 6,
    minHeight: 48,
    paddingHorizontal: 16,
    borderRadius: 24,
    zIndex: 4,
  },
  sheetBackdrop: {
    flex: 1,
    justifyContent: "flex-end",
    backgroundColor: "rgba(0,0,0,0.45)",
  },
  sheet: {
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    paddingHorizontal: spacing.md,
    paddingTop: spacing.md,
    gap: 4,
  },
  sheetTitle: {
    textAlign: "right",
    marginBottom: 8,
  },
  sheetRow: {
    minHeight: 48,
    justifyContent: "center",
  },
});
