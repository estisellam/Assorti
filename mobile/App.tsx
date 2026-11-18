import { useEffect, useState } from "react";
import {
  Rubik_400Regular,
  Rubik_500Medium,
  Rubik_600SemiBold,
  Rubik_700Bold,
  useFonts,
} from "@expo-google-fonts/rubik";
import { StatusBar } from "expo-status-bar";
import { ActivityIndicator, StyleSheet, View } from "react-native";
import { I18nextProvider } from "react-i18next";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { AccessibilityProvider } from "./src/accessibility";
import { AppAccessibilityShell } from "./src/components/accessibility/AppAccessibilityShell";
import { AccessibleText } from "./src/components/ui/AccessibleText";
import { ErrorBoundary } from "./src/components/ui/ErrorBoundary";
import { AuthProvider } from "./src/auth/AuthContext";
import { i18n, hydrateLanguage } from "./src/locales";
import { RootNavigator } from "./src/navigation/RootNavigator";
import { colors } from "./src/theme/colors";

export default function App() {
  const [fontsLoaded, fontError] = useFonts({
    Rubik_400Regular,
    Rubik_500Medium,
    Rubik_600SemiBold,
    Rubik_700Bold,
  });
  const [languageReady, setLanguageReady] = useState(false);

  useEffect(() => {
    void hydrateLanguage().finally(() => setLanguageReady(true));
  }, []);

  return (
    <AccessibilityProvider>
      <I18nextProvider i18n={i18n}>
        <SafeAreaProvider>
          {(!fontsLoaded && !fontError) || !languageReady ? (
            <View style={styles.loading} accessibilityLabel={i18n.t("common.loading")}>
              <ActivityIndicator size="large" color={colors.button.primary} />
              <AccessibleText variant="md" style={styles.loadingText}>
                {i18n.t("common.loading")}
              </AccessibleText>
            </View>
          ) : (
            <AuthProvider>
              <View
                accessibilityLanguage={i18n.language === "en" ? "en-US" : "he-IL"}
                style={styles.flex}
              >
                <AppAccessibilityShell>
                  <ErrorBoundary>
                    <RootNavigator />
                  </ErrorBoundary>
                </AppAccessibilityShell>
                <StatusBar style="light" />
              </View>
            </AuthProvider>
          )}
        </SafeAreaProvider>
      </I18nextProvider>
    </AccessibilityProvider>
  );
}

const styles = StyleSheet.create({
  flex: {
    flex: 1,
  },
  loading: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.background,
    gap: 12,
  },
  loadingText: {
    textAlign: "center",
  },
});
