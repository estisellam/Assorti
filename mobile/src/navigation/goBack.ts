import type { NavigationProp } from "@react-navigation/native";

import type { RootStackParamList } from "./types";

export function goBackOrHome(
  navigation: Pick<NavigationProp<RootStackParamList>, "canGoBack" | "goBack" | "navigate">,
) {
  if (navigation.canGoBack()) {
    navigation.goBack();
    return;
  }
  navigation.navigate("Tabs", { screen: "Home" });
}
