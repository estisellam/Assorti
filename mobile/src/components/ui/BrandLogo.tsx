import { Image, StyleSheet, View } from "react-native";

import { AccessibleText } from "./AccessibleText";
import { sizing, spacing } from "../../theme";

const LOGO = require("../../../assets/logo.png");
const WORDMARK = require("../../../assets/logo-wordmark.png");

type BrandLogoProps = {
  subtitle?: string;
  size?: "hero" | "compact" | "header";
};

export function BrandLogo({ subtitle, size = "hero" }: BrandLogoProps) {
  const style =
    size === "hero" ? styles.hero : size === "header" ? styles.header : styles.compact;
  return (
    <View
      style={size === "header" ? styles.headerWrap : styles.wrap}
      accessible
      accessibilityRole="image"
      accessibilityLabel="Assorti"
    >
      <Image
        source={size === "header" ? WORDMARK : LOGO}
        style={style}
        resizeMode="contain"
        accessibilityIgnoresInvertColors
      />
      {subtitle ? (
        <AccessibleText variant="md" colorVariant="secondary" style={styles.subtitle}>
          {subtitle}
        </AccessibleText>
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: {
    alignItems: "center",
    marginBottom: spacing.lg,
  },
  headerWrap: {
    flexShrink: 0,
    width: sizing.logoHeaderWidth,
    height: sizing.logoHeaderHeight,
    justifyContent: "center",
  },
  hero: {
    width: sizing.logoHeroWidth,
    height: sizing.logoHeroHeight,
    maxWidth: "90%",
  },
  compact: {
    width: sizing.logoCompactWidth,
    height: sizing.logoCompactHeight,
  },
  header: {
    width: sizing.logoHeaderWidth,
    height: sizing.logoHeaderHeight,
  },
  subtitle: {
    textAlign: "center",
    marginTop: spacing.sm,
    paddingHorizontal: spacing.md,
  },
});
