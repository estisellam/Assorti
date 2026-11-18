/**
 * Desktop Assorté luxury palette, mapped for React Native.
 * High-contrast accessibility overlay lives in accessibility/themes.ts.
 */
export const colors = {
  background: "#0F0F10",
  surface: "#171717",
  surfaceLight: "#242424",
  border: "rgba(255, 255, 255, 0.08)",
  borderStrong: "rgba(255, 255, 255, 0.12)",

  blush: "#E9C9CF",
  olive: "#7A8462",
  softOlive: "#A7B08A",

  text: {
    /** #F8F8F8 on #0F0F10 */
    primary: "#F8F8F8",
    /** #B9B9B9 on #0F0F10 */
    secondary: "#B9B9B9",
    /** Dark label on blush/olive buttons */
    inverse: "#0F0F10",
    error: "#C95C5C",
    success: "#A7B08A",
    disabled: "#767676",
  },

  /** Semantic roles (Nocturne Atelier). Blush is brand/CTA; olive is success. */
  accent: "#E9C9CF",
  surfaceElevated: "#1C1C1E",
  success: "#A7B08A",
  warning: "#C4A574",
  error: "#C95C5C",
  disabled: "#767676",

  button: {
    primary: "#E9C9CF",
    primaryPressed: "#D4B0B8",
    primaryDisabled: "#5C4A4E",
    secondary: "#242424",
    secondaryPressed: "#2E2E2E",
    focusRing: "#E9C9CF",
  },

  focus: {
    outline: "#E9C9CF",
    outlineWidth: 2,
  },

  inputBackground: "rgba(255, 255, 255, 0.035)",
  cardBackground: "rgba(255, 255, 255, 0.03)",
} as const;

export type TextColorVariant = keyof typeof colors.text;
