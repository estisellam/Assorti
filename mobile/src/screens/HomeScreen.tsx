import { Ionicons } from "@expo/vector-icons";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  ActivityIndicator,
  Pressable,
  RefreshControl,
  ScrollView,
  StyleSheet,
  View,
} from "react-native";
import { useFocusEffect, useNavigation, type CompositeNavigationProp } from "@react-navigation/native";
import type { BottomTabNavigationProp } from "@react-navigation/bottom-tabs";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";

import { useAccessibility } from "../accessibility";
import { calendarService, outfitService, wardrobeService } from "../api";
import { ApiError } from "../api/client";
import type { CalendarEvent, ClothingItem, OutfitResponse } from "../api/types";
import { AdeleAvatar } from "../components/chat/AdeleAvatar";
import { OutfitCard } from "../components/outfits/OutfitCard";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { BrandLogo } from "../components/ui/BrandLogo";
import { CachedRemoteImage } from "../components/ui/CachedRemoteImage";
import { EmptyState, PremiumCard, SectionHeader } from "../components/ui/PremiumSurface";
import { ScreenContent } from "../components/ui/ScreenContent";
import { categoryTranslationKey } from "../components/wardrobe/categoryLabels";
import { garmentLabel } from "../components/wardrobe/garmentLabels";
import { garmentDisplayName, garmentInitials } from "../components/wardrobe/garmentName";
import { getLocaleDirection } from "../locales";
import { useLayout } from "../hooks/useLayout";
import type { MainTabParamList, RootStackParamList } from "../navigation/types";
import { colors, radius, spacing } from "../theme";

type HomeNav = CompositeNavigationProp<
  BottomTabNavigationProp<MainTabParamList, "Home">,
  NativeStackNavigationProp<RootStackParamList>
>;

type CategorySummary = {
  key: string;
  label: string;
  count: number;
  imagePath?: string | null;
};

export default function HomeScreen() {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const layout = useLayout();
  const navigation = useNavigation<HomeNav>();
  const [isLoading, setIsLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [items, setItems] = useState<ClothingItem[]>([]);
  const [outfits, setOutfits] = useState<OutfitResponse[]>([]);
  const [events, setEvents] = useState<CalendarEvent[]>([]);

  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";
  const textAlign = isRtl ? "right" : "left";
  const rowDirection = isRtl ? "row-reverse" : "row";
  const locale = i18n.language.startsWith("he") ? "he-IL" : "en-US";

  const load = useCallback(async () => {
    setError(null);
    const [itemsRes, outfitsRes, eventsRes] = await Promise.all([
      wardrobeService.listItems(),
      outfitService.list(),
      calendarService.listUpcoming(3),
    ]);
    setItems(itemsRes.items);
    setOutfits(outfitsRes.items);
    setEvents(eventsRes.items);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        await load();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : t("overview.loadError"));
      } finally {
        setIsLoading(false);
      }
    })();
  }, [load, t]);

  useFocusEffect(
    useCallback(() => {
      void load().catch((err) => {
        setError(err instanceof ApiError ? err.message : t("overview.loadError"));
      });
    }, [load, t]),
  );

  const onRefresh = useCallback(async () => {
    setRefreshing(true);
    try {
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("overview.loadError"));
    } finally {
      setRefreshing(false);
    }
  }, [load, t]);

  const hasLoadedWardrobe = !isLoading && !error;
  const emptyWardrobe = hasLoadedWardrobe && items.length === 0;
  const hasWardrobeItems = hasLoadedWardrobe && items.length > 0;
  const recentLook = outfits[0] ?? null;
  const nextEvent = events[0] ?? null;
  const favoriteCount = useMemo(() => items.filter((item) => item.is_favorite).length, [items]);
  const categorySummaries = useMemo(
    () => buildCategorySummaries(items, i18n.language, t),
    [i18n.language, items, t],
  );
  const todayLabel = useMemo(
    () =>
      new Intl.DateTimeFormat(locale, {
        weekday: "long",
        month: "long",
        day: "numeric",
      }).format(new Date()),
    [locale],
  );
  const eventContext = nextEvent
    ? [nextEvent.date_label, garmentLabel(nextEvent.occasion, i18n.language), nextEvent.dress_code]
        .filter(Boolean)
        .join(" · ")
    : "";

  const stats = [
    { label: t("overview.items"), value: items.length },
    { label: t("overview.outfits"), value: outfits.length },
    { label: t("overview.favorites"), value: favoriteCount },
    { label: t("overview.categories"), value: categorySummaries.length },
  ];

  return (
    <View style={[styles.safe, { backgroundColor: palette.background }]}>
      <ScreenContent>
        <ScrollView
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={() => void onRefresh()} tintColor={colors.blush} />
          }
          contentContainerStyle={[styles.content, { paddingBottom: spacing.xl * 2 }]}
        >
          <View style={[styles.topBar, { flexDirection: rowDirection }]}>
            <BrandLogo size="header" />
            <View style={styles.dateBlock}>
              <AccessibleText
                variant="xs"
                weight="semiBold"
                colorVariant="secondary"
                style={[styles.eyebrow, { textAlign, writingDirection: direction }]}
              >
                {t("common.appName")}
              </AccessibleText>
              <AccessibleText variant="sm" style={{ textAlign, writingDirection: direction }}>
                {todayLabel}
              </AccessibleText>
            </View>
          </View>

          {error ? (
            <EmptyState icon="alert-circle-outline" title={t("overview.loadError")} body={error} />
          ) : isLoading ? (
            <LoadingDashboard />
          ) : (
            <>
              <PremiumCard style={styles.heroCard}>
                <View style={[styles.heroHeader, { flexDirection: rowDirection }]}>
                  <View style={styles.heroCopy}>
                    <AccessibleText
                      variant="display"
                      weight="bold"
                      style={[styles.heroTitle, { textAlign, writingDirection: direction }]}
                    >
                      {t("overview.wearToday")}
                    </AccessibleText>
                    <AccessibleText
                      variant="md"
                      colorVariant="secondary"
                      style={[styles.heroBody, { textAlign, writingDirection: direction }]}
                    >
                      {emptyWardrobe ? t("overview.emptyAdele") : t("overview.askToday")}
                    </AccessibleText>
                  </View>
                  <AdeleAvatar size={layout.isCompact ? 52 : 60} />
                </View>

                <View style={[styles.heroActions, { flexDirection: rowDirection }]}>
                  <AccessibleButton
                    accessibilityLabel={emptyWardrobe ? t("overview.firstGarment") : t("overview.wearToday")}
                    accessibilityHint={emptyWardrobe ? t("overview.firstGarmentHint") : t("chat.quickActionHint")}
                    onPress={() =>
                      emptyWardrobe
                        ? navigation.navigate("Wardrobe", { openAdd: true })
                        : navigation.navigate("Chat", { initialPrompt: t("chat.quickActions.todayLook") })
                    }
                    containerStyle={styles.primaryCta}
                  >
                    <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
                      {emptyWardrobe ? t("overview.firstGarment") : t("overview.wearToday")}
                    </AccessibleText>
                  </AccessibleButton>
                  {hasWardrobeItems ? (
                    <Pressable
                      accessibilityRole="button"
                      accessibilityLabel={t("overview.quickAddItem")}
                      onPress={() => navigation.navigate("Wardrobe", { openAdd: true })}
                      style={({ pressed }) => [
                        styles.iconAction,
                        { borderColor: palette.border, opacity: pressed ? 0.82 : 1 },
                      ]}
                    >
                      <Ionicons name="add" size={20} color={colors.blush} />
                    </Pressable>
                  ) : null}
                </View>
              </PremiumCard>

              <View style={[styles.statsGrid, { flexDirection: rowDirection }]}>
                {stats.map((stat) => (
                  <PremiumCard key={stat.label} subtle style={styles.statCard}>
                    <AccessibleText variant="xxl" weight="bold" style={styles.statValue}>
                      {stat.value}
                    </AccessibleText>
                    <AccessibleText
                      variant="xs"
                      colorVariant="secondary"
                      style={[styles.statLabel, { writingDirection: direction }]}
                    >
                      {stat.label}
                    </AccessibleText>
                  </PremiumCard>
                ))}
              </View>

              <PremiumCard style={[styles.insight, { flexDirection: rowDirection }]}>
                <View style={styles.insightIcon}>
                  <Ionicons name="sparkles-outline" size={20} color={colors.blush} />
                </View>
                <View style={styles.insightText}>
                  <AccessibleText variant="sm" weight="semiBold" style={{ textAlign, writingDirection: direction }}>
                    {t("overview.adeleInsight")}
                  </AccessibleText>
                  <AccessibleText
                    variant="sm"
                    colorVariant="secondary"
                    style={{ textAlign, writingDirection: direction }}
                  >
                    {emptyWardrobe ? t("overview.insightEmpty") : t("overview.insightWithWardrobe")}
                  </AccessibleText>
                </View>
              </PremiumCard>

              {nextEvent ? (
                <Pressable
                  onPress={() => navigation.navigate("Calendar")}
                  style={({ pressed }) => [styles.pressable, { opacity: pressed ? 0.86 : 1 }]}
                  accessibilityRole="button"
                >
                  <PremiumCard style={styles.todayPanel}>
                    <AccessibleText
                      variant="xs"
                      colorVariant="secondary"
                      style={[styles.eyebrow, { textAlign, writingDirection: direction }]}
                    >
                      {t("overview.todayContext")}
                    </AccessibleText>
                    <AccessibleText variant="lg" weight="semiBold" style={{ textAlign, writingDirection: direction }}>
                      {nextEvent.title}
                    </AccessibleText>
                    <AccessibleText
                      variant="sm"
                      colorVariant="secondary"
                      style={{ textAlign, writingDirection: direction }}
                    >
                      {eventContext}
                    </AccessibleText>
                    {nextEvent.linked_outfit_name ? (
                      <AccessibleText variant="sm" style={{ color: colors.blush, textAlign, writingDirection: direction }}>
                        {nextEvent.linked_outfit_name}
                      </AccessibleText>
                    ) : null}
                  </PremiumCard>
                </Pressable>
              ) : (
                <PremiumCard subtle style={styles.todayPanel}>
                  <AccessibleText
                    variant="xs"
                    colorVariant="secondary"
                    style={[styles.eyebrow, { textAlign, writingDirection: direction }]}
                  >
                    {t("overview.todayContext")}
                  </AccessibleText>
                  <AccessibleText variant="sm" colorVariant="secondary" style={{ textAlign, writingDirection: direction }}>
                    {t("overview.noEventToday")}
                  </AccessibleText>
                </PremiumCard>
              )}

              {categorySummaries.length > 0 ? (
                <View style={styles.section}>
                  <SectionHeader
                    title={t("overview.categoryBreakdown")}
                    actionLabel={t("overview.viewAllLooks")}
                    onAction={() => navigation.navigate("Wardrobe")}
                  />
                  <ScrollView
                    horizontal
                    showsHorizontalScrollIndicator={false}
                    contentContainerStyle={[styles.categoryRail, { flexDirection: rowDirection }]}
                  >
                    {categorySummaries.slice(0, 6).map((category) => (
                      <Pressable
                        key={category.key}
                        accessibilityRole="button"
                        accessibilityLabel={category.label}
                        onPress={() => navigation.navigate("Wardrobe")}
                        style={({ pressed }) => [styles.categoryCard, { opacity: pressed ? 0.86 : 1 }]}
                      >
                        <CachedRemoteImage
                          path={category.imagePath}
                          alt={category.label}
                          fallbackLabel={category.label.slice(0, 2)}
                          style={styles.categoryImage}
                        />
                        <View style={styles.categoryScrim}>
                          <AccessibleText
                            variant="xs"
                            weight="semiBold"
                            numberOfLines={1}
                            style={[styles.categoryName, { textAlign, writingDirection: direction }]}
                          >
                            {category.label}
                          </AccessibleText>
                          <AccessibleText
                            variant="xs"
                            colorVariant="secondary"
                            style={{ textAlign, writingDirection: direction }}
                          >
                            {t("wardrobe.itemCount", { count: category.count })}
                          </AccessibleText>
                        </View>
                      </Pressable>
                    ))}
                  </ScrollView>
                </View>
              ) : null}

              {recentLook ? (
                <View style={styles.section}>
                  <SectionHeader
                    title={t("overview.recentLook")}
                    actionLabel={t("overview.viewAllLooks")}
                    onAction={() => navigation.navigate("Outfits")}
                  />
                  <OutfitCard outfit={recentLook} compact onPress={() => navigation.navigate("Outfits")} />
                </View>
              ) : hasWardrobeItems ? (
                <EmptyState
                  icon="shirt-outline"
                  title={t("outfits.empty")}
                  body={t("overview.quickAskAdele")}
                />
              ) : null}

              {hasWardrobeItems ? (
                <View style={styles.section}>
                  <SectionHeader
                    title={t("navigation.wardrobeTab")}
                    onAction={() => navigation.navigate("Wardrobe")}
                    actionLabel={t("overview.viewAllLooks")}
                  />
                  <ScrollView
                    horizontal
                    showsHorizontalScrollIndicator={false}
                    contentContainerStyle={[styles.itemRail, { flexDirection: rowDirection }]}
                  >
                    {items.slice(0, 8).map((item) => {
                      const name = garmentDisplayName(item, i18n.language);
                      return (
                        <Pressable
                          key={item.id}
                          accessibilityRole="button"
                          accessibilityLabel={name}
                          onPress={() => navigation.navigate("ClothingDetail", { itemId: item.id })}
                          style={({ pressed }) => [styles.itemTile, { opacity: pressed ? 0.86 : 1 }]}
                        >
                          <CachedRemoteImage
                            path={item.fashion_metadata?.image_variants?.thumbnail ?? item.image_url ?? item.image_path}
                            alt={name}
                            fallbackLabel={garmentInitials(name)}
                            style={styles.itemImage}
                          />
                          <AccessibleText
                            variant="xs"
                            weight="medium"
                            numberOfLines={2}
                            style={[styles.itemName, { textAlign, writingDirection: direction }]}
                          >
                            {name}
                          </AccessibleText>
                        </Pressable>
                      );
                    })}
                  </ScrollView>
                </View>
              ) : null}
            </>
          )}
        </ScrollView>
      </ScreenContent>
    </View>
  );
}

function buildCategorySummaries(
  items: ClothingItem[],
  language: string,
  t: (key: string, options?: Record<string, unknown>) => string,
): CategorySummary[] {
  const summaries = new Map<string, CategorySummary>();
  for (const item of items) {
    const key = item.category_id || item.category_name || "unknown";
    const translationKey = categoryTranslationKey(item.category_name);
    const label = translationKey ? t(translationKey) : garmentLabel(item.category_name, language);
    const current = summaries.get(key);
    const imagePath = item.fashion_metadata?.image_variants?.thumbnail ?? item.image_url ?? item.image_path;
    if (current) {
      summaries.set(key, {
        ...current,
        count: current.count + 1,
        imagePath: current.imagePath ?? imagePath,
      });
    } else {
      summaries.set(key, {
        key,
        label,
        count: 1,
        imagePath,
      });
    }
  }
  return [...summaries.values()].sort((a, b) => b.count - a.count);
}

function LoadingDashboard() {
  return (
    <View style={styles.loading}>
      <ActivityIndicator size="large" color={colors.blush} />
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  content: { gap: spacing.lg },
  topBar: {
    alignItems: "center",
    justifyContent: "space-between",
    gap: spacing.md,
    paddingTop: spacing.sm,
  },
  dateBlock: {
    flex: 1,
    minWidth: 0,
  },
  eyebrow: {
    letterSpacing: 1.2,
    textTransform: "uppercase",
  },
  heroCard: {
    gap: spacing.md,
    padding: spacing.lg,
  },
  heroHeader: {
    alignItems: "center",
    gap: spacing.md,
  },
  heroCopy: {
    flex: 1,
    minWidth: 0,
    gap: spacing.xs,
  },
  heroTitle: {
    color: colors.text.primary,
  },
  heroBody: {
    maxWidth: 360,
  },
  heroActions: {
    alignItems: "center",
    gap: spacing.sm,
  },
  primaryCta: {
    flex: 1,
    minHeight: 54,
  },
  iconAction: {
    width: 54,
    height: 54,
    borderRadius: radius.control,
    borderWidth: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.cardBackground,
  },
  statsGrid: {
    flexWrap: "wrap",
    gap: spacing.sm,
  },
  statCard: {
    flexBasis: "47%",
    flexGrow: 1,
    minHeight: 92,
    justifyContent: "center",
    gap: spacing.xs,
  },
  statValue: {
    color: colors.softOlive,
    textAlign: "center",
  },
  statLabel: {
    textAlign: "center",
    letterSpacing: 1,
    textTransform: "uppercase",
  },
  pressable: {},
  todayPanel: {
    gap: spacing.xs,
  },
  insight: {
    gap: spacing.sm,
    alignItems: "center",
  },
  insightIcon: {
    width: 42,
    height: 42,
    borderRadius: 21,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.cardBackground,
  },
  insightText: {
    flex: 1,
    gap: 2,
  },
  section: {
    gap: spacing.sm,
  },
  categoryRail: {
    gap: spacing.sm,
    paddingVertical: spacing.xs,
  },
  categoryCard: {
    width: 148,
    height: 188,
    borderRadius: radius.card,
    overflow: "hidden",
    backgroundColor: colors.surfaceLight,
  },
  categoryImage: {
    width: "100%",
    height: "100%",
  },
  categoryScrim: {
    position: "absolute",
    start: 0,
    end: 0,
    bottom: 0,
    gap: 2,
    padding: spacing.sm,
    backgroundColor: "rgba(15, 15, 16, 0.78)",
  },
  categoryName: {
    color: colors.text.primary,
    letterSpacing: 0.8,
    textTransform: "uppercase",
  },
  itemRail: {
    gap: spacing.sm,
    paddingVertical: spacing.xs,
  },
  itemTile: {
    width: 104,
    gap: spacing.xs,
  },
  itemImage: {
    width: 104,
    height: 132,
    borderRadius: radius.control,
    backgroundColor: colors.surfaceLight,
  },
  itemName: {
    minHeight: 36,
  },
  loading: {
    minHeight: 360,
    alignItems: "center",
    justifyContent: "center",
  },
});
