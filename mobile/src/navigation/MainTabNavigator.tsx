import { Ionicons } from "@expo/vector-icons";
import { createBottomTabNavigator } from "@react-navigation/bottom-tabs";
import { useTranslation } from "react-i18next";
import { Platform, StyleSheet, View } from "react-native";

import { useAccessibility } from "../accessibility";
import { useAuth } from "../auth/AuthContext";
import { CachedRemoteImage } from "../components/ui/CachedRemoteImage";
import { useLayout } from "../hooks/useLayout";
import { getLocaleDirection } from "../locales/direction";
import ChatScreen from "../screens/ChatScreen";
import HomeScreen from "../screens/HomeScreen";
import OutfitsScreen from "../screens/OutfitsScreen";
import ProfileScreen from "../screens/ProfileScreen";
import WardrobeScreen from "../screens/WardrobeScreen";
import { colors } from "../theme/colors";
import { MIN_TOUCH_TARGET } from "../theme/typography";
import type { MainTabParamList } from "./types";

const Tab = createBottomTabNavigator<MainTabParamList>();

const TAB_ICONS: Record<
  keyof MainTabParamList,
  { active: keyof typeof Ionicons.glyphMap; inactive: keyof typeof Ionicons.glyphMap }
> = {
  Home: { active: "home", inactive: "home-outline" },
  Chat: { active: "sparkles", inactive: "sparkles-outline" },
  Wardrobe: { active: "shirt", inactive: "shirt-outline" },
  Outfits: { active: "albums", inactive: "albums-outline" },
  Profile: { active: "person-circle", inactive: "person-circle-outline" },
};

export function MainTabNavigator() {
  const { t, i18n } = useTranslation();
  const { palette } = useAccessibility();
  const { user } = useAuth();
  const layout = useLayout();
  const direction = getLocaleDirection(i18n.language);
  const initials = (user?.display_name || user?.email || t("profile.guest")).slice(0, 2);

  return (
    <Tab.Navigator
      screenOptions={({ route }) => ({
        headerShown: false,
        tabBarHideOnKeyboard: true,
        tabBarLabelPosition: "below-icon",
        tabBarIcon: ({ focused, color, size }) => {
          if (route.name === "Profile" && user?.avatar_url) {
            return (
              <View
                style={[
                  styles.avatarRing,
                  {
                    borderColor: focused ? colors.blush : palette.border,
                    width: size + 8,
                    height: size + 8,
                    borderRadius: (size + 8) / 2,
                  },
                ]}
              >
                <CachedRemoteImage
                  path={user.avatar_url}
                  alt={t("profile.avatarAlt")}
                  fallbackLabel={initials}
                  style={{
                    width: size + 2,
                    height: size + 2,
                    borderRadius: (size + 2) / 2,
                  }}
                />
              </View>
            );
          }
          const icons = TAB_ICONS[route.name];
          return <Ionicons name={focused ? icons.active : icons.inactive} size={size} color={color} />;
        },
        tabBarLabelStyle: {
          writingDirection: direction,
          fontSize: 12,
          fontWeight: "600",
        },
        tabBarItemStyle: {
          paddingTop: 4,
          minHeight: MIN_TOUCH_TARGET,
        },
        tabBarStyle: {
          backgroundColor: palette.background,
          borderTopColor: palette.border,
          paddingBottom: Math.max(layout.insets.bottom, Platform.OS === "ios" ? 8 : 6),
          minHeight: layout.tabBarMinHeight,
          height: layout.tabBarMinHeight,
        },
        tabBarActiveTintColor: colors.blush,
        tabBarInactiveTintColor: palette.text.secondary,
      })}
    >
      <Tab.Screen
        name="Home"
        component={HomeScreen}
        options={{
          tabBarAccessibilityLabel: t("navigation.overviewTab"),
          tabBarLabel: t("navigation.overviewTab"),
        }}
      />
      <Tab.Screen
        name="Chat"
        component={ChatScreen}
        options={{
          tabBarAccessibilityLabel: t("navigation.chatTab"),
          tabBarLabel: t("navigation.adeleTab"),
        }}
      />
      <Tab.Screen
        name="Wardrobe"
        component={WardrobeScreen}
        options={{
          tabBarAccessibilityLabel: t("navigation.wardrobeTab"),
          tabBarLabel: t("navigation.wardrobeTab"),
        }}
      />
      <Tab.Screen
        name="Outfits"
        component={OutfitsScreen}
        options={{
          tabBarAccessibilityLabel: t("navigation.looksTab"),
          tabBarLabel: t("navigation.looksTab"),
        }}
      />
      <Tab.Screen
        name="Profile"
        component={ProfileScreen}
        options={{
          tabBarAccessibilityLabel: t("navigation.profileTab"),
          tabBarLabel: t("navigation.youTab"),
        }}
      />
    </Tab.Navigator>
  );
}

const styles = StyleSheet.create({
  avatarRing: {
    borderWidth: 1.5,
    alignItems: "center",
    justifyContent: "center",
    overflow: "hidden",
  },
});
