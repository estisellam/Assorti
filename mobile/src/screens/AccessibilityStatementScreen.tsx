import type { ReactNode } from "react";
import { SafeAreaView, ScrollView, StyleSheet, View } from "react-native";
import { useTranslation } from "react-i18next";

import { AccessibleText } from "../components/ui/AccessibleText";
import { useAccessibility } from "../accessibility";
import { getLocaleDirection } from "../locales";
import { colors } from "../theme/colors";

const FEATURE_KEYS = [
  "rtl",
  "screenReader",
  "fontScaling",
  "touchTargets",
  "contrast",
  "images",
  "focus",
] as const;

export default function AccessibilityStatementScreen() {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const direction = getLocaleDirection(i18n.language);
  const isRtl = direction === "rtl";

  return (
    <SafeAreaView style={[styles.safeArea, { backgroundColor: palette.background }]}>
      <ScrollView
        contentContainerStyle={styles.content}
        accessibilityRole="scrollbar"
      >
      <AccessibleText
        variant="display"
        weight="bold"
        accessibilityRole="header"
        style={styles.title}
      >
        {t("accessibility.statementTitle")}
      </AccessibleText>

      <Section title={t("accessibility.complianceLevel")}>
        <AccessibleText variant="md" colorVariant="primary">
          {t("accessibility.complianceDescription")}
        </AccessibleText>
        <AccessibleText variant="sm" colorVariant="secondary" style={styles.paragraphGap}>
          {t("accessibility.standardReference")}
        </AccessibleText>
      </Section>

      <Section title={t("accessibility.contactTitle")}>
        <AccessibleText variant="md">{t("accessibility.contactName")}</AccessibleText>
        <AccessibleText variant="md" style={styles.paragraphGap}>
          {t("accessibility.contactEmail")}
        </AccessibleText>
        <AccessibleText variant="md">{t("accessibility.contactPhone")}</AccessibleText>
      </Section>

      <Section title={t("accessibility.featuresTitle")}>
        {FEATURE_KEYS.map((key) => (
          <View
            key={key}
            style={[styles.featureRow, { flexDirection: isRtl ? "row-reverse" : "row" }]}
            accessibilityRole="text"
          >
            <AccessibleText variant="md" style={styles.bullet}>
              {"•"}
            </AccessibleText>
            <AccessibleText variant="md" style={styles.featureText}>
              {t(`accessibility.features.${key}`)}
            </AccessibleText>
          </View>
        ))}
      </Section>

      <AccessibleText variant="sm" colorVariant="secondary" style={styles.footer}>
        {t("accessibility.lastUpdated")}
      </AccessibleText>
      </ScrollView>
    </SafeAreaView>
  );
}

function Section({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <View style={styles.section} accessibilityRole="summary">
      <AccessibleText variant="lg" weight="semiBold" accessibilityRole="header">
        {title}
      </AccessibleText>
      <View style={styles.sectionBody}>{children}</View>
    </View>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    paddingHorizontal: 20,
    paddingTop: 16,
    paddingBottom: 24,
    backgroundColor: colors.background,
  },
  title: {
    marginBottom: 24,
  },
  section: {
    marginBottom: 28,
  },
  sectionBody: {
    marginTop: 10,
    gap: 6,
  },
  paragraphGap: {
    marginTop: 8,
  },
  featureRow: {
    alignItems: "flex-start",
    marginBottom: 8,
    gap: 8,
  },
  bullet: {
    minWidth: 16,
    textAlign: "center",
  },
  featureText: {
    flex: 1,
  },
  footer: {
    marginTop: 8,
  },
});
