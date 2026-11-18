import { ScrollView, StyleSheet } from "react-native";
import { useTranslation } from "react-i18next";

import { AccessibleText } from "../components/ui/AccessibleText";
import { colors, spacing } from "../theme";

export default function LegalInfoScreen() {
  const { t } = useTranslation();
  return (
    <ScrollView contentContainerStyle={styles.content}>
      <AccessibleText variant="lg" weight="semiBold" style={styles.block}>
        {t("legal.draftBanner")}
      </AccessibleText>
      <AccessibleText variant="md" style={styles.block}>
        {t("legal.privacyBody")}
      </AccessibleText>
      <AccessibleText variant="md" style={styles.block}>
        {t("legal.termsBody")}
      </AccessibleText>
      <AccessibleText variant="sm" colorVariant="secondary" style={styles.block}>
        {t("legal.hostingNote")}
      </AccessibleText>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  content: {
    padding: spacing.lg,
    backgroundColor: colors.background,
    gap: spacing.md,
  },
  block: {
    textAlign: "left",
  },
});
