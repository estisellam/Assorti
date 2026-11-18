import { useTranslation } from "react-i18next";
import { StyleSheet, View } from "react-native";

import { useAccessibility } from "../accessibility";
import { useAuth } from "../auth/AuthContext";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import AccessibilityStatementScreen from "./AccessibilityStatementScreen";
import { colors } from "../theme/colors";

type SettingsScreenProps = {
  onOpenAccessibility: () => void;
  showAccessibility: boolean;
  onCloseAccessibility: () => void;
};

export default function SettingsScreen({
  onOpenAccessibility,
  showAccessibility,
}: SettingsScreenProps) {
  const { t } = useTranslation();
  const { palette } = useAccessibility();
  const { user, logout } = useAuth();

  if (showAccessibility) {
    return (
      <View style={[styles.flex, { backgroundColor: palette.background }]}>
        <AccessibilityStatementScreen />
      </View>
    );
  }

  return (
    <View style={[styles.safe, { backgroundColor: palette.background }]}>
      {user ? (
        <AccessibleText variant="md" colorVariant="secondary" style={styles.user}>
          {user.display_name}
        </AccessibleText>
      ) : null}

      <View style={styles.actions}>
        <AccessibleButton
          accessibilityLabel={t("settings.accessibilityStatement")}
          accessibilityHint={t("settings.accessibilityStatementHint")}
          onPress={onOpenAccessibility}
          containerStyle={styles.actionButton}
        >
          <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
            {t("settings.accessibilityStatement")}
          </AccessibleText>
        </AccessibleButton>

        <AccessibleButton
          variant="secondary"
          accessibilityLabel={t("settings.logout")}
          accessibilityHint={t("settings.logoutHint")}
          onPress={() => void logout()}
          containerStyle={styles.actionButton}
        >
          <AccessibleText variant="md" weight="medium">
            {t("settings.logout")}
          </AccessibleText>
        </AccessibleButton>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  flex: {
    flex: 1,
    backgroundColor: colors.background,
  },
  safe: {
    flex: 1,
    backgroundColor: colors.background,
    padding: 16,
  },
  user: {
    marginBottom: 24,
  },
  actions: {
    gap: 12,
  },
  actionButton: {
    width: "100%",
  },
});
