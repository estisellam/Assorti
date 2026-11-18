import type { NavigatorScreenParams } from "@react-navigation/native";

export type MainTabParamList = {
  Home: undefined;
  Chat: { initialPrompt?: string; mustIncludeItemIds?: string[] } | undefined;
  Wardrobe: { openAdd?: boolean } | undefined;
  Outfits: undefined;
  Profile: undefined;
};

export type RootStackParamList = {
  Tabs: NavigatorScreenParams<MainTabParamList>;
  Outfits: undefined;
  Insights: undefined;
  Settings: undefined;
  Calendar: undefined;
  ClothingDetail: { itemId: string };
  Legal: undefined;
};
