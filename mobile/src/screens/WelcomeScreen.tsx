import { useTranslation } from "react-i18next";
import { StyleSheet, View } from "react-native";

import { useAccessibility } from "../accessibility";
import { AdeleAvatar } from "../components/chat/AdeleAvatar";
import { AccessibleButton } from "../components/ui/AccessibleButton";
import { AccessibleText } from "../components/ui/AccessibleText";
import { BrandLogo } from "../components/ui/BrandLogo";
import { colors, spacing } from "../theme";
import { useSafeAreaInsets } from "react-native-safe-area-context";

type WelcomeScreenProps = {
  onContinue: () => void;
};

export default function WelcomeScreen({ onContinue }: WelcomeScreenProps) {
  const { t } = useTranslation();
  const { palette } = useAccessibility();
  const insets = useSafeAreaInsets();

  return (
    <View style={[styles.safe, { backgroundColor: palette.background, paddingTop: insets.top }]}>
      <View style={styles.content}>
        <BrandLogo size="compact" />
        <AccessibleText variant="sm" colorVariant="secondary" style={styles.eyebrow}>
          {t("welcome.eyebrow")}
        </AccessibleText>
        <AdeleAvatar size={112} />
        <AccessibleText variant="display" weight="bold" style={styles.hello}>
          {t("welcome.hello")}
        </AccessibleText>
        <AccessibleText variant="md" colorVariant="secondary" style={styles.body}>
          {t("welcome.body")}
        </AccessibleText>
        <AccessibleButton
          accessibilityLabel={t("welcome.continue")}
          accessibilityHint={t("welcome.continueHint")}
          onPress={onContinue}
          containerStyle={styles.cta}
        >
          <AccessibleText variant="md" colorVariant="inverse" weight="semiBold">
            {t("welcome.continue")}
          </AccessibleText>
        </AccessibleButton>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  safe: {
    flex: 1,
    backgroundColor: colors.background,
  },
  content: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.xl,
    gap: spacing.md,
  },
  eyebrow: {
    textAlign: "center",
    letterSpacing: 1.4,
  },
  hello: {
    textAlign: "center",
  },
  body: {
    textAlign: "center",
  },
  cta: {
    marginTop: spacing.md,
    alignSelf: "stretch",
  },
});
