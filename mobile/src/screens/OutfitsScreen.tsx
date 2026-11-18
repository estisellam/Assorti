import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, Alert, FlatList, Modal, Pressable, RefreshControl, ScrollView, StyleSheet, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { useFocusEffect, useNavigation } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";

import { useAccessibility } from "../accessibility";
import { outfitService } from "../api";
import { ApiError } from "../api/client";
import type { OutfitResponse } from "../api/types";
import { OutfitCard } from "../components/outfits/OutfitCard";
import { CachedRemoteImage } from "../components/ui/CachedRemoteImage";
import { AccessibleText } from "../components/ui/AccessibleText";
import { EmptyState, PremiumCard, SectionHeader } from "../components/ui/PremiumSurface";
import { ScreenHeader } from "../components/ui/ScreenHeader";
import { garmentLabel } from "../components/wardrobe/garmentLabels";
import { garmentDisplayName, garmentInitials } from "../components/wardrobe/garmentName";
import { getLocaleDirection } from "../locales";
import type { RootStackParamList } from "../navigation/types";
import { colors, radius, spacing } from "../theme";

export default function OutfitsScreen({ hideHeader = false }: { hideHeader?: boolean }) {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";
  const textAlign = isRtl ? "right" : "left";
  const [outfits, setOutfits] = useState<OutfitResponse[]>([]);
  const [selectedOutfit, setSelectedOutfit] = useState<OutfitResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    setError(null);
    const response = await outfitService.list();
    setOutfits(response.items);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        await load();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : t("outfits.loadError"));
      } finally {
        setIsLoading(false);
      }
    })();
  }, [load, t]);

  useFocusEffect(
    useCallback(() => {
      void load().catch((err) => {
        setError(err instanceof ApiError ? err.message : t("outfits.loadError"));
      });
    }, [load, t]),
  );

  const confirmDelete = useCallback(
    (outfit: OutfitResponse) => {
      Alert.alert(t("outfits.deleteTitle"), t("outfits.deleteMessage"), [
        { text: t("wardrobe.cancel"), style: "cancel" },
        {
          text: t("outfits.deleteConfirm"),
          style: "destructive",
          onPress: () => {
            void (async () => {
              try {
                await outfitService.deleteOutfit(outfit.id);
                setOutfits((current) => current.filter((entry) => entry.id !== outfit.id));
              } catch (err) {
                setError(err instanceof ApiError ? err.message : t("outfits.deleteError"));
              }
            })();
          },
        },
      ]);
    },
    [t],
  );

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: palette.background }]} edges={[]}>
      {!hideHeader ? <ScreenHeader title={t("outfits.title")} /> : null}
      {isLoading ? (
        <ActivityIndicator size="large" color={colors.button.primary} style={styles.loader} />
      ) : error ? (
        <AccessibleText variant="md" colorVariant="error" style={styles.body}>
          {error}
        </AccessibleText>
      ) : (
        <FlatList
          data={outfits}
          keyExtractor={(item) => item.id}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={async () => {
                setRefreshing(true);
                try {
                  await load();
                } finally {
                  setRefreshing(false);
                }
              }}
              tintColor={colors.blush}
            />
          }
          contentContainerStyle={styles.list}
          renderItem={({ item }) => (
            <OutfitCard outfit={item} onPress={setSelectedOutfit} onDelete={confirmDelete} />
          )}
          ListEmptyComponent={
            <EmptyState icon="shirt-outline" title={t("outfits.empty")} />
          }
        />
      )}
      <Modal
        visible={selectedOutfit !== null}
        animationType="slide"
        onRequestClose={() => setSelectedOutfit(null)}
      >
        <SafeAreaView style={[styles.safe, { backgroundColor: palette.background }]} edges={["left", "right", "bottom"]}>
          <ScreenHeader title={selectedOutfit?.name ?? t("outfits.title")} onBack={() => setSelectedOutfit(null)} showLogo={false} />
          {selectedOutfit ? (
            <ScrollView contentContainerStyle={styles.detailContent}>
              <PremiumCard style={styles.detailHero}>
                <AccessibleText variant="display" weight="bold" style={{ textAlign, writingDirection: direction }}>
                  {selectedOutfit.name}
                </AccessibleText>
                {selectedOutfit.occasion || selectedOutfit.style_label ? (
                  <AccessibleText variant="sm" colorVariant="secondary" style={{ textAlign, writingDirection: direction }}>
                    {[selectedOutfit.style_label, selectedOutfit.occasion]
                      .filter(Boolean)
                      .map((value) => garmentLabel(String(value), i18n.language))
                      .join(" · ")}
                  </AccessibleText>
                ) : null}
                {selectedOutfit.description ? (
                  <AccessibleText variant="md" colorVariant="secondary" style={{ textAlign, writingDirection: direction }}>
                    {selectedOutfit.description}
                  </AccessibleText>
                ) : null}
              </PremiumCard>
              <SectionHeader title={t("chat.outfit.theLook")} />
              <ScrollView
                horizontal
                showsHorizontalScrollIndicator={false}
                contentContainerStyle={[styles.carousel, { flexDirection: isRtl ? "row-reverse" : "row" }]}
                snapToAlignment="start"
              >
                {(selectedOutfit.clothing_items ?? []).map((item) => {
                  const name = garmentDisplayName(item, i18n.language);
                  const imagePath = item.fashion_metadata?.image_variants?.display ?? item.image_url ?? item.image_path;
                  return (
                    <Pressable
                      key={item.id}
                      accessibilityRole="button"
                      accessibilityLabel={name}
                      onPress={() => {
                        setSelectedOutfit(null);
                        navigation.navigate("ClothingDetail", { itemId: item.id });
                      }}
                      style={[styles.garmentCard, { borderColor: palette.border, backgroundColor: palette.surface }]}
                    >
                      <CachedRemoteImage
                        path={imagePath}
                        alt={name}
                        fallbackLabel={garmentInitials(name)}
                        style={styles.garmentImage}
                      />
                      <AccessibleText variant="sm" weight="semiBold" numberOfLines={2} style={styles.garmentName}>
                        {name}
                      </AccessibleText>
                    </Pressable>
                  );
                })}
              </ScrollView>
              {!(selectedOutfit.clothing_items ?? []).length ? (
                <EmptyState icon="shirt-outline" title={t("outfits.noItems")} />
              ) : null}
            </ScrollView>
          ) : null}
        </SafeAreaView>
      </Modal>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  loader: { marginTop: spacing.xl },
  body: { padding: spacing.md },
  list: { padding: spacing.md, paddingBottom: spacing.xl },
  detailContent: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  detailHero: { gap: spacing.sm },
  carousel: { gap: spacing.md, paddingVertical: spacing.sm, paddingEnd: 48 },
  garmentCard: {
    width: 236,
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: radius.card,
    padding: spacing.sm,
    gap: spacing.sm,
  },
  garmentImage: {
    width: "100%",
    aspectRatio: 3 / 4,
    borderRadius: radius.control,
    backgroundColor: colors.button.secondary,
  },
  garmentName: {
    textAlign: "center",
  },
});
