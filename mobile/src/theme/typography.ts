import { TextStyle } from "react-native";

import { colors } from "./colors";

/** Minimum touch target per WCAG 2.2 / platform guidelines (48 dp). */
export const MIN_TOUCH_TARGET = 48;

/** Default cap for OS font scaling to reduce layout breakage. */
export const DEFAULT_MAX_FONT_SIZE_MULTIPLIER = 2.0;

export const fontFamily = {
  regular: "Rubik_400Regular",
  medium: "Rubik_500Medium",
  semiBold: "Rubik_600SemiBold",
  bold: "Rubik_700Bold",
} as const;

export const fontSize = {
  xs: 12,
  sm: 14,
  md: 16,
  lg: 18,
  xl: 20,
  xxl: 24,
  display: 28,
} as const;

export type TypographyVariant = keyof typeof fontSize;

const lineHeightMultiplier: Record<TypographyVariant, number> = {
  xs: 1.5,
  sm: 1.5,
  md: 1.5,
  lg: 1.45,
  xl: 1.4,
  xxl: 1.35,
  display: 1.3,
};

export function getTypographyStyle(
  variant: TypographyVariant,
  weight: keyof typeof fontFamily = "regular",
): TextStyle {
  const size = fontSize[variant];
  return {
    fontFamily: fontFamily[weight],
    fontSize: size,
    lineHeight: Math.ceil(size * lineHeightMultiplier[variant]),
    color: colors.text.primary,
  };
}

export const typography = {
  fontFamily,
  fontSize,
  minTouchTarget: MIN_TOUCH_TARGET,
  defaultMaxFontSizeMultiplier: DEFAULT_MAX_FONT_SIZE_MULTIPLIER,
  allowFontScaling: true,
  getStyle: getTypographyStyle,
} as const;
