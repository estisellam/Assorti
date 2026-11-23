import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

export type ThemeSetting = "system" | "day" | "evening";
type EffectiveTheme = "light" | "dark";

const STORAGE_KEY = "assortie-theme-setting";

interface ThemeContextValue {
  setting: ThemeSetting;
  effectiveTheme: EffectiveTheme;
  setSetting: (setting: ThemeSetting) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

function readStoredSetting(): ThemeSetting {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === "day" || stored === "evening" || stored === "system") {
      return stored;
    }
  } catch {
    // Storage may be unavailable (private browsing); fall back to the default.
  }
  return "system";
}

function prefersDark(): boolean {
  if (typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches;
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [setting, setSettingState] = useState<ThemeSetting>(readStoredSetting);
  const [systemPrefersDark, setSystemPrefersDark] = useState(prefersDark);

  useEffect(() => {
    if (typeof window.matchMedia !== "function") {
      return undefined;
    }
    const media = window.matchMedia("(prefers-color-scheme: dark)");
    const handleChange = (event: MediaQueryListEvent) => setSystemPrefersDark(event.matches);
    media.addEventListener("change", handleChange);
    return () => media.removeEventListener("change", handleChange);
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (setting === "system") {
      root.removeAttribute("data-theme");
    } else {
      root.setAttribute("data-theme", setting);
    }
  }, [setting]);

  function setSetting(next: ThemeSetting): void {
    setSettingState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Ignore storage access errors; the setting still applies for this session.
    }
  }

  const effectiveTheme: EffectiveTheme =
    setting === "evening" ? "dark" : setting === "day" ? "light" : systemPrefersDark ? "dark" : "light";

  const value = useMemo(
    () => ({ setting, effectiveTheme, setSetting }),
    [setting, effectiveTheme],
  );

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used within a ThemeProvider.");
  }
  return context;
}
