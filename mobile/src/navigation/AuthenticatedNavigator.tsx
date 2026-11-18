import { useTranslation } from "react-i18next";
import { View } from "react-native";
import { useNavigation, useRoute, type RouteProp } from "@react-navigation/native";
import type { NativeStackNavigationProp } from "@react-navigation/native-stack";

import { ScreenHeader } from "../components/ui/ScreenHeader";
import { colors } from "../theme";
import CalendarScreen from "../screens/CalendarScreen";
import ClothingDetailScreen from "../screens/ClothingDetailScreen";
import InsightsScreen from "../screens/InsightsScreen";
import OutfitsScreen from "../screens/OutfitsScreen";
import LegalInfoScreen from "../screens/LegalInfoScreen";
import SettingsScreen from "../screens/SettingsScreen";
import { goBackOrHome } from "./goBack";
import { MainTabNavigator } from "./MainTabNavigator";
import type { RootStackParamList } from "./types";
import { createNativeStackNavigator } from "@react-navigation/native-stack";
import { useState } from "react";

const Stack = createNativeStackNavigator<RootStackParamList>();

function CalendarStackScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScreenHeader title={t("calendar.title")} onBack={() => goBackOrHome(navigation)} />
      <CalendarScreen hideHeader />
    </View>
  );
}

function ClothingDetailStackScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const route = useRoute<RouteProp<RootStackParamList, "ClothingDetail">>();
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScreenHeader title={t("wardrobe.detailTitle")} onBack={() => goBackOrHome(navigation)} />
      <ClothingDetailScreen itemId={route.params.itemId} />
    </View>
  );
}

function OutfitsStackScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScreenHeader title={t("outfits.title")} onBack={() => goBackOrHome(navigation)} />
      <OutfitsScreen hideHeader />
    </View>
  );
}

function InsightsStackScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScreenHeader title={t("insights.title")} onBack={() => goBackOrHome(navigation)} />
      <InsightsScreen />
    </View>
  );
}

function SettingsStackScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  const [showAccessibility, setShowAccessibility] = useState(false);
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScreenHeader
        title={showAccessibility ? t("settings.accessibilityStatement") : t("settings.title")}
        showLogo
        onBack={() => (showAccessibility ? setShowAccessibility(false) : goBackOrHome(navigation))}
      />
      <SettingsScreen
        showAccessibility={showAccessibility}
        onOpenAccessibility={() => setShowAccessibility(true)}
        onCloseAccessibility={() => setShowAccessibility(false)}
      />
    </View>
  );
}

function LegalStackScreen() {
  const { t } = useTranslation();
  const navigation = useNavigation<NativeStackNavigationProp<RootStackParamList>>();
  return (
    <View style={{ flex: 1, backgroundColor: colors.background }}>
      <ScreenHeader title={t("legal.title")} onBack={() => goBackOrHome(navigation)} />
      <LegalInfoScreen />
    </View>
  );
}

export function AuthenticatedNavigator() {
  return (
    <Stack.Navigator screenOptions={{ headerShown: false, animation: "slide_from_left" }}>
      <Stack.Screen name="Tabs" component={MainTabNavigator} />
      <Stack.Screen name="Outfits" component={OutfitsStackScreen} />
      <Stack.Screen name="Insights" component={InsightsStackScreen} />
      <Stack.Screen name="Settings" component={SettingsStackScreen} />
      <Stack.Screen name="Calendar" component={CalendarStackScreen} />
      <Stack.Screen name="ClothingDetail" component={ClothingDetailStackScreen} />
      <Stack.Screen name="Legal" component={LegalStackScreen} />
    </Stack.Navigator>
  );
}
