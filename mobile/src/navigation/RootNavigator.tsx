import { useCallback, useEffect, useState } from "react";
import { NavigationContainer } from "@react-navigation/native";
import { ActivityIndicator, StyleSheet, View } from "react-native";
import * as SecureStore from "expo-secure-store";

import { useAuth } from "../auth/AuthContext";
import LoginScreen from "../screens/LoginScreen";
import WelcomeScreen from "../screens/WelcomeScreen";
import { AuthenticatedNavigator } from "./AuthenticatedNavigator";
import { colors } from "../theme/colors";

const WELCOME_KEY = "assorti_has_seen_welcome";

export function RootNavigator() {
  const { isAuthenticated, isLoading } = useAuth();
  const [welcomeReady, setWelcomeReady] = useState(false);
  const [hasSeenWelcome, setHasSeenWelcome] = useState(false);

  useEffect(() => {
    let mounted = true;
    void SecureStore.getItemAsync(WELCOME_KEY).then((value) => {
      if (mounted) setHasSeenWelcome(value === "1");
    }).catch(() => {
      // A preference read failure must not trap sign-in behind a spinner.
    }).finally(() => {
      if (mounted) setWelcomeReady(true);
    });
    return () => { mounted = false; };
  }, []);

  const completeWelcome = useCallback(() => {
    setHasSeenWelcome(true);
    void SecureStore.setItemAsync(WELCOME_KEY, "1").catch(() => {
      // Keep onboarding usable for this session if preference storage is unavailable.
    });
  }, []);

  if (isLoading || !welcomeReady) {
    return (
      <View style={styles.loading}>
        <ActivityIndicator size="large" color={colors.button.primary} />
      </View>
    );
  }

  return (
    <NavigationContainer>
      {!isAuthenticated ? (
        <LoginScreen />
      ) : hasSeenWelcome ? (
        <AuthenticatedNavigator />
      ) : (
        <WelcomeScreen onContinue={completeWelcome} />
      )}
    </NavigationContainer>
  );
}

const styles = StyleSheet.create({
  loading: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.background,
  },
});
