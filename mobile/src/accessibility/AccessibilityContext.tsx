import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { Platform, type TextStyle, type ViewStyle } from "react-native";
import * as SecureStore from "expo-secure-store";

import { fontFamily } from "../theme/typography";
import { resolvePalette, type AccessiblePalette } from "./themes";
import {
  DEFAULT_ACCESSIBILITY_PREFERENCES,
  INCREASED_TEXT_SCALE,
  type AccessibilityPreferenceKey,
  type AccessibilityPreferences,
} from "./types";

const STORAGE_KEY = "assorti_accessibility_preferences";

type AccessibilityContextValue = {
  preferences: AccessibilityPreferences;
  palette: AccessiblePalette;
  textScale: number;
  fontFamilyName: string;
  toggle: (key: AccessibilityPreferenceKey) => void;
  setPreference: (key: AccessibilityPreferenceKey, value: boolean) => void;
  resetPreferences: () => void;
  getTextStyle: (base?: TextStyle) => TextStyle;
  getInputStyle: () => TextStyle;
  getInteractiveHighlightStyle: () => ViewStyle;
  isMenuOpen: boolean;
  openMenu: () => void;
  closeMenu: () => void;
};

const AccessibilityContext = createContext<AccessibilityContextValue | undefined>(undefined);

const READABLE_FONT = Platform.select({
  ios: "Arial Hebrew",
  android: "sans-serif",
  default: fontFamily.regular,
}) as string;

async function loadPreferences(): Promise<AccessibilityPreferences> {
  try {
    const raw = await SecureStore.getItemAsync(STORAGE_KEY);
    if (!raw) {
      return DEFAULT_ACCESSIBILITY_PREFERENCES;
    }
    const parsed = JSON.parse(raw) as Partial<AccessibilityPreferences>;
    return { ...DEFAULT_ACCESSIBILITY_PREFERENCES, ...parsed };
  } catch {
    return DEFAULT_ACCESSIBILITY_PREFERENCES;
  }
}

async function savePreferences(preferences: AccessibilityPreferences): Promise<void> {
  try {
    await SecureStore.setItemAsync(STORAGE_KEY, JSON.stringify(preferences));
  } catch {
    // Non-fatal if secure storage is unavailable.
  }
}

export function AccessibilityProvider({ children }: { children: ReactNode }) {
  const [preferences, setPreferences] = useState<AccessibilityPreferences>(
    DEFAULT_ACCESSIBILITY_PREFERENCES,
  );
  const [isMenuOpen, setIsMenuOpen] = useState(false);

  useEffect(() => {
    void loadPreferences().then(setPreferences);
  }, []);

  const persist = useCallback((next: AccessibilityPreferences) => {
    setPreferences(next);
    void savePreferences(next);
  }, []);

  const toggle = useCallback(
    (key: AccessibilityPreferenceKey) => {
      persist({ ...preferences, [key]: !preferences[key] });
    },
    [persist, preferences],
  );

  const setPreference = useCallback(
    (key: AccessibilityPreferenceKey, value: boolean) => {
      persist({ ...preferences, [key]: value });
    },
    [persist, preferences],
  );

  const resetPreferences = useCallback(() => {
    persist(DEFAULT_ACCESSIBILITY_PREFERENCES);
  }, [persist]);

  const palette = useMemo(
    () => resolvePalette(preferences.highContrast),
    [preferences.highContrast],
  );

  const textScale = preferences.increasedTextSize ? INCREASED_TEXT_SCALE : 1;
  const fontFamilyName = preferences.readableFont ? READABLE_FONT : fontFamily.regular;

  const getTextStyle = useCallback(
    (base: TextStyle = {}): TextStyle => {
      const scaled = {
        ...base,
        fontFamily: preferences.readableFont ? fontFamilyName : base.fontFamily ?? fontFamilyName,
      };
      if (preferences.increasedTextSize && typeof base.fontSize === "number") {
        scaled.fontSize = Math.round(base.fontSize * textScale);
      }
      if (preferences.increasedTextSize && typeof base.lineHeight === "number") {
        scaled.lineHeight = Math.round(base.lineHeight * textScale);
      }
      if (preferences.readableFont) {
        scaled.letterSpacing = 0.35;
      }
      return scaled;
    },
    [fontFamilyName, preferences.increasedTextSize, preferences.readableFont, textScale],
  );

  const getInputStyle = useCallback((): TextStyle => {
    return {
      color: palette.text.primary,
      backgroundColor: palette.surface,
      borderColor: palette.border,
      fontFamily: fontFamilyName,
      ...(preferences.increasedTextSize ? { fontSize: Math.round(16 * textScale) } : { fontSize: 16 }),
      ...(preferences.readableFont ? { letterSpacing: 0.35 } : null),
    };
  }, [fontFamilyName, palette, preferences.increasedTextSize, preferences.readableFont, textScale]);

  const getInteractiveHighlightStyle = useCallback((): ViewStyle => {
    if (!preferences.highlightInteractive) {
      return {};
    }
    return {
      borderWidth: 2,
      borderColor: palette.highlight,
      borderStyle: "solid",
    };
  }, [palette.highlight, preferences.highlightInteractive]);

  const value = useMemo(
    () => ({
      preferences,
      palette,
      textScale,
      fontFamilyName,
      toggle,
      setPreference,
      resetPreferences,
      getTextStyle,
      getInputStyle,
      getInteractiveHighlightStyle,
      isMenuOpen,
      openMenu: () => setIsMenuOpen(true),
      closeMenu: () => setIsMenuOpen(false),
    }),
    [
      preferences,
      palette,
      textScale,
      fontFamilyName,
      toggle,
      setPreference,
      resetPreferences,
      getTextStyle,
      getInputStyle,
      getInteractiveHighlightStyle,
      isMenuOpen,
    ],
  );

  return (
    <AccessibilityContext.Provider value={value}>{children}</AccessibilityContext.Provider>
  );
}

export function useAccessibility(): AccessibilityContextValue {
  const context = useContext(AccessibilityContext);
  if (!context) {
    throw new Error("useAccessibility must be used within AccessibilityProvider");
  }
  return context;
}

export { AccessibilityContext };
