import { colors as baseColors } from "../theme/colors";

export type AccessiblePalette = {
  background: string;
  surface: string;
  border: string;
  text: {
    primary: string;
    secondary: string;
    inverse: string;
    error: string;
    success: string;
    disabled: string;
  };
  button: {
    primary: string;
    primaryPressed: string;
    primaryDisabled: string;
    secondary: string;
    secondaryPressed: string;
    focusRing: string;
  };
  focus: {
    outline: string;
    outlineWidth: number;
  };
  highlight: string;
};

export const standardPalette: AccessiblePalette = {
  background: baseColors.background,
  surface: baseColors.surface,
  border: "rgba(255, 255, 255, 0.16)",
  text: {
    primary: baseColors.text.primary,
    secondary: baseColors.text.secondary,
    inverse: baseColors.text.inverse,
    error: baseColors.text.error,
    success: baseColors.text.success,
    disabled: baseColors.text.disabled,
  },
  button: { ...baseColors.button },
  focus: { ...baseColors.focus },
  highlight: "#E9C9CF",
};

export const highContrastPalette: AccessiblePalette = {
  background: "#000000",
  surface: "#111111",
  border: "#FFFFFF",
  text: {
    primary: "#FFFFFF",
    secondary: "#F5F5F5",
    inverse: "#000000",
    error: "#FF6B6B",
    success: "#7CFC00",
    disabled: "#BDBDBD",
  },
  button: {
    primary: "#FFFF00",
    primaryPressed: "#E6E600",
    primaryDisabled: "#666666",
    secondary: "#FFFFFF",
    secondaryPressed: "#E0E0E0",
    focusRing: "#00FFFF",
  },
  focus: {
    outline: "#00FFFF",
    outlineWidth: 3,
  },
  highlight: "#FFFF00",
};

export function resolvePalette(highContrast: boolean): AccessiblePalette {
  return highContrast ? highContrastPalette : standardPalette;
}
