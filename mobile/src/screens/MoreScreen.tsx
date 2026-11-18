import { useState } from "react";
import { useTranslation } from "react-i18next";
import { StyleSheet, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { useAccessibility } from "../accessibility";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { colors, spacing } from "../theme";
import InsightsScreen from "./InsightsScreen";
import OutfitsScreen from "./OutfitsScreen";
import SettingsScreen from "./SettingsScreen";

type MorePage = "menu" | "outfits" | "insights" | "settings";

export default function MoreScreen() {
  const { t } = useTranslation();
  const { palette } = useAccessibility();
  const [page, setPage] = useState<MorePage>("menu");
  const [showAccessibility, setShowAccessibility] = useState(false);

  if (page === "outfits") {
    return (
      <View style={styles.flex}>
        <BackBar onPress={() => setPage("menu")} />
        <OutfitsScreen />
      </View>
    );
  }
  if (page === "insights") {
    return (
      <View style={styles.flex}>
        <BackBar onPress={() => setPage("menu")} />
        <InsightsScreen />
      </View>
    );
  }
  if (page === "settings") {
    return (
      <View style={styles.flex}>
        {showAccessibility ? null : <BackBar onPress={() => setPage("menu")} />}
        <SettingsScreen
          showAccessibility={showAccessibility}
          onOpenAccessibility={() => setShowAccessibility(true)}
          onCloseAccessibility={() => setShowAccessibility(false)}
        />
      </View>
    );
  }

  return (
    <SafeAreaView style={[styles.safe, { backgroundColor: palette.background }]} edges={["top"]}>
      <AccessibleText variant="xl" weight="bold" style={styles.title} accessibilityRole="header">
        {t("navigation.moreTab")}
      </AccessibleText>
      <View style={styles.actions}>
        <AccessibleButton
          accessibilityLabel={t("outfits.title")}
          accessibilityHint={t("more.openHint")}
          onPress={() => setPage("outfits")}
        >
          <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
            {t("outfits.title")}
          </AccessibleText>
        </AccessibleButton>
        <AccessibleButton
          accessibilityLabel={t("insights.title")}
          accessibilityHint={t("more.openHint")}
          onPress={() => setPage("insights")}
        >
          <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
            {t("insights.title")}
          </AccessibleText>
        </AccessibleButton>
        <AccessibleButton
          variant="secondary"
          accessibilityLabel={t("settings.title")}
          accessibilityHint={t("more.openHint")}
          onPress={() => setPage("settings")}
        >
          <AccessibleText variant="md" weight="semiBold">
            {t("settings.title")}
          </AccessibleText>
        </AccessibleButton>
      </View>
    </SafeAreaView>
  );
}

function BackBar({ onPress }: { onPress: () => void }) {
  const { t } = useTranslation();
  const { palette } = useAccessibility();
  return (
    <SafeAreaView edges={["top"]} style={{ backgroundColor: palette.background }}>
      <View style={styles.backBar}>
        <AccessibleButton
          variant="secondary"
          accessibilityLabel={t("common.back")}
          accessibilityHint={t("accessibility.backHint")}
          onPress={onPress}
          containerStyle={styles.backButton}
        >
          <AccessibleText variant="sm">{t("common.back")}</AccessibleText>
        </AccessibleButton>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1, backgroundColor: colors.background },
  safe: { flex: 1, backgroundColor: colors.background, padding: spacing.md },
  title: { marginBottom: spacing.lg },
  actions: { gap: spacing.sm },
  backBar: { paddingHorizontal: spacing.md, paddingBottom: 4 },
  backButton: { alignSelf: "flex-end" },
});
