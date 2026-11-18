export type AccessibilityPreferences = {
  highContrast: boolean;
  increasedTextSize: boolean;
  readableFont: boolean;
  highlightInteractive: boolean;
};

export type AccessibilityPreferenceKey = keyof AccessibilityPreferences;

export const DEFAULT_ACCESSIBILITY_PREFERENCES: AccessibilityPreferences = {
  highContrast: false,
  increasedTextSize: false,
  readableFont: false,
  highlightInteractive: false,
};

/** Minimum touch target per platform guidance (44pt). */
export const MIN_HIT_AREA = 44;

/** Text scale when increased text size is enabled. */
export const INCREASED_TEXT_SCALE = 1.28;
