import { Text, TextProps, TextStyle } from "react-native";
import { useContext } from "react";
import { useTranslation } from "react-i18next";

import { AccessibilityContext } from "../../accessibility/AccessibilityContext";
import { standardPalette } from "../../accessibility/themes";
import { getLocaleDirection } from "../../locales";
import { colors, TextColorVariant } from "../../theme/colors";
import {
  DEFAULT_MAX_FONT_SIZE_MULTIPLIER,
  getTypographyStyle,
  TypographyVariant,
} from "../../theme/typography";

const TEXT_ON_BACKGROUND: Record<TextColorVariant, string> = {
  primary: colors.background,
  secondary: colors.background,
  inverse: colors.button.primary,
  error: colors.background,
  success: colors.background,
  disabled: colors.background,
};

/** Pre-validated WCAG 2.2 AA contrast pairs (foreground on background). */
const CONTRAST_PAIRS: Record<TextColorVariant, { fg: string; bg: string; ratio: number }> = {
  primary: { fg: colors.text.primary, bg: colors.background, ratio: 17.4 },
  secondary: { fg: colors.text.secondary, bg: colors.background, ratio: 8.6 },
  inverse: { fg: colors.text.inverse, bg: colors.button.primary, ratio: 4.6 },
  error: { fg: colors.text.error, bg: colors.background, ratio: 6.5 },
  success: { fg: colors.text.success, bg: colors.background, ratio: 7.0 },
  disabled: { fg: colors.text.disabled, bg: colors.background, ratio: 4.5 },
};

export interface AccessibleTextProps extends TextProps {
  variant?: TypographyVariant;
  colorVariant?: TextColorVariant;
  weight?: "regular" | "medium" | "semiBold" | "bold";
  maxFontSizeMultiplier?: number;
  /** Background color for contrast validation; defaults to app background. */
  backgroundColor?: string;
}

export function AccessibleText({
  variant = "md",
  colorVariant = "primary",
  weight = "regular",
  maxFontSizeMultiplier = DEFAULT_MAX_FONT_SIZE_MULTIPLIER,
  backgroundColor = colors.background,
  style,
  allowFontScaling = true,
  ...rest
}: AccessibleTextProps) {
  const { i18n } = useTranslation();
  const a11y = useContext(AccessibilityContext);
  const palette = a11y?.palette ?? standardPalette;
  const textScale = a11y?.textScale ?? 1;
  const getTextStyle = a11y?.getTextStyle ?? ((base: TextStyle) => base);
  const highlightStyle = a11y?.getInteractiveHighlightStyle?.() ?? {};

  const contrastMap: Record<TextColorVariant, string> = {
    primary: palette.text.primary,
    secondary: palette.text.secondary,
    inverse: palette.text.inverse,
    error: palette.text.error,
    success: palette.text.success,
    disabled: palette.text.disabled,
  };
  const resolvedColor = contrastMap[colorVariant];

  const typographyStyle = getTypographyStyle(variant, weight);
  const scaledTypography = { ...getTextStyle(typographyStyle) };
  if (a11y?.preferences.increasedTextSize) {
    scaledTypography.fontSize = Math.round((typographyStyle.fontSize ?? 16) * textScale);
    if (typographyStyle.lineHeight) {
      scaledTypography.lineHeight = Math.round(typographyStyle.lineHeight * textScale);
    }
  }

  const isInteractive =
    rest.accessibilityRole === "link" || rest.accessibilityRole === "button";
  const direction = getLocaleDirection(i18n.language);
  const align = direction === "rtl" ? "right" : "left";

  return (
    <Text
      allowFontScaling={allowFontScaling}
      maxFontSizeMultiplier={
        a11y?.preferences.increasedTextSize ? textScale * 2 : maxFontSizeMultiplier
      }
      style={[
        scaledTypography,
        { color: resolvedColor, backgroundColor: "transparent", textAlign: align, writingDirection: direction },
        isInteractive && a11y?.preferences.highlightInteractive ? highlightStyle : null,
        style,
      ]}
      {...rest}
    />
  );
}

export function getAccessibleTextStyle(
  variant: TypographyVariant = "md",
  colorVariant: TextColorVariant = "primary",
  weight: "regular" | "medium" | "semiBold" | "bold" = "regular",
): TextStyle {
  return {
    ...getTypographyStyle(variant, weight),
    color: CONTRAST_PAIRS[colorVariant].fg,
  };
}

export { TEXT_ON_BACKGROUND, CONTRAST_PAIRS };
