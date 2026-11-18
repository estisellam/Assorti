import { useCallback, useEffect, useState } from "react";
import { useTranslation } from "react-i18next";
import { ActivityIndicator, RefreshControl, ScrollView, StyleSheet, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { useAccessibility } from "../accessibility";
import { analyticsService } from "../api";
import { ApiError } from "../api/client";
import { AccessibleText } from "../components/ui/AccessibleText";
import { EmptyState, PremiumCard } from "../components/ui/PremiumSurface";
import { ScreenHeader } from "../components/ui/ScreenHeader";
import { garmentLabel } from "../components/wardrobe/garmentLabels";
import { getLocaleDirection } from "../locales";
import { colors, radius, spacing } from "../theme";

type CountRow = { label: string; value: number };
type AnalyticsPayload = {
  total_items?: number;
  wardrobe_distribution?: CountRow[];
  color_distribution?: CountRow[];
  season_distribution?: CountRow[];
  category_usage?: CountRow[];
  outfit_summary?: { saved?: number; favorite?: number; generated?: number };
};

export default function InsightsScreen() {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsPayload | null>(null);

  const load = useCallback(async () => {
    setError(null);
    setAnalytics(await analyticsService.loadWardrobeAnalytics());
  }, []);

  useEffect(() => {
    (async () => {
      try {
        await load();
      } catch (err) {
        setError(err instanceof ApiError ? err.message : t("insights.loadError"));
      } finally {
        setIsLoading(false);
      }
    })();
  }, [load, t]);

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: palette.background }]} edges={[]}>
      <ScreenHeader title={t("insights.title")} />
      {isLoading ? (
        <ActivityIndicator size="large" color={colors.button.primary} style={styles.loader} />
      ) : error ? (
        <AccessibleText variant="md" colorVariant="error" style={styles.body}>
          {error}
        </AccessibleText>
      ) : (
        <ScrollView
          refreshControl={<RefreshControl refreshing={false} onRefresh={() => void load()} tintColor={colors.blush} />}
          contentContainerStyle={styles.content}
        >
          {analytics && hasInsightData(analytics) ? (
            <>
              <PremiumCard style={[styles.heroCard, { alignItems: isRtl ? "flex-end" : "flex-start" }]}>
                <AccessibleText variant="sm" colorVariant="secondary" style={{ writingDirection: direction }}>
                  {t("insights.totalItems")}
                </AccessibleText>
                <AccessibleText variant="xxl" weight="bold" style={{ color: colors.blush }}>
                  {analytics.total_items ?? 0}
                </AccessibleText>
                <AccessibleText variant="sm" colorVariant="secondary" style={{ writingDirection: direction }}>
                  {t("insights.totalItemsHint")}
                </AccessibleText>
              </PremiumCard>
              <BarChartCard
                title={t("insights.categoryDistribution")}
                description={t("insights.categoryDistributionHint")}
                rows={analytics.wardrobe_distribution ?? []}
                language={i18n.language}
              />
              <BarChartCard
                title={t("insights.colorDistribution")}
                description={t("insights.colorDistributionHint")}
                rows={analytics.color_distribution ?? []}
                language={i18n.language}
              />
              <BarChartCard
                title={t("insights.categoryUsage")}
                description={t("insights.categoryUsageHint")}
                rows={analytics.category_usage ?? []}
                language={i18n.language}
              />
              {analytics.outfit_summary ? (
                <PremiumCard style={styles.card}>
                  <AccessibleText variant="lg" weight="semiBold">
                    {t("insights.savedLooks")}
                  </AccessibleText>
                  <View style={styles.summaryRow}>
                    <SummaryMetric label={t("insights.saved")} value={analytics.outfit_summary.saved ?? 0} />
                    <SummaryMetric label={t("insights.favorite")} value={analytics.outfit_summary.favorite ?? 0} />
                    <SummaryMetric label={t("insights.generated")} value={analytics.outfit_summary.generated ?? 0} />
                  </View>
                  <AccessibleText variant="sm" colorVariant="secondary">
                    {t("insights.savedLooksHint")}
                  </AccessibleText>
                </PremiumCard>
              ) : null}
            </>
          ) : (
            <EmptyState icon="analytics-outline" title={t("insights.empty")} />
          )}
        </ScrollView>
      )}
    </SafeAreaView>
  );
}

function hasInsightData(payload: AnalyticsPayload): boolean {
  return Boolean(
    payload.total_items ||
      payload.wardrobe_distribution?.length ||
      payload.color_distribution?.length ||
      payload.category_usage?.length ||
      payload.outfit_summary,
  );
}

function localizedLabel(label: string, language: string): string {
  return garmentLabel(label, language) || label.replace(/_/g, " ");
}

function BarChartCard({
  title,
  description,
  rows,
  language,
}: {
  title: string;
  description: string;
  rows: CountRow[];
  language: string;
}) {
  if (!rows.length) {
    return null;
  }
  const max = Math.max(...rows.map((row) => row.value), 1);
  const direction = getLocaleDirection(language);
  const isRtl = direction === "rtl";
  return (
    <PremiumCard style={styles.card}>
      <AccessibleText variant="lg" weight="semiBold">
        {title}
      </AccessibleText>
      {rows.slice(0, 6).map((row) => (
        <View key={`${row.label}-${row.value}`} style={styles.barRow}>
          <View style={[styles.barLabelRow, { flexDirection: isRtl ? "row-reverse" : "row" }]}>
            <AccessibleText
              variant="sm"
              numberOfLines={1}
              style={[styles.barLabel, { textAlign: isRtl ? "right" : "left", writingDirection: direction }]}
            >
              {localizedLabel(row.label, language)}
            </AccessibleText>
            <AccessibleText variant="sm" weight="semiBold">
              {row.value}
            </AccessibleText>
          </View>
          <View style={styles.track}>
            <View style={[styles.fill, { width: `${Math.max(6, (row.value / max) * 100)}%` }]} />
          </View>
        </View>
      ))}
      <AccessibleText variant="sm" colorVariant="secondary">
        {description}
      </AccessibleText>
    </PremiumCard>
  );
}

function SummaryMetric({ label, value }: { label: string; value: number }) {
  return (
    <View style={styles.metric}>
      <AccessibleText variant="xl" weight="bold" style={{ color: colors.blush }}>
        {value}
      </AccessibleText>
      <AccessibleText variant="xs" colorVariant="secondary">
        {label}
      </AccessibleText>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.background },
  loader: { marginTop: spacing.xl },
  body: { padding: spacing.md },
  content: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  heroCard: {
    gap: spacing.xs,
  },
  card: {
    gap: spacing.md,
  },
  barRow: { gap: spacing.xs },
  barLabelRow: {
    flexDirection: "row",
    justifyContent: "space-between",
    gap: spacing.sm,
  },
  barLabel: { flex: 1 },
  track: {
    height: 8,
    borderRadius: 4,
    backgroundColor: colors.surfaceLight,
    overflow: "hidden",
  },
  fill: {
    height: "100%",
    borderRadius: 4,
    backgroundColor: colors.blush,
  },
  summaryRow: {
    flexDirection: "row",
    gap: spacing.sm,
  },
  metric: {
    flex: 1,
    borderRadius: radius.control,
    padding: spacing.sm,
    backgroundColor: colors.surface,
    alignItems: "center",
  },
});
