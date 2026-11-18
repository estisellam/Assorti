import { useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import {
  LAYOUT,
  chatBubbleMaxWidth,
  contentMaxWidth,
  formMaxWidth,
  screenPaddingForWidth,
  wardrobeColumnCount,
} from "../layout/layoutMetrics";
import { spacing } from "../theme/spacing";

export function useLayout() {
  const { width, height, fontScale } = useWindowDimensions();
  const insets = useSafeAreaInsets();
  const screenPadding = screenPaddingForWidth(width);
  const gridGap = spacing.sm;
  const usableWidth = Math.max(0, width - insets.left - insets.right);
  const listWidth = Math.max(0, Math.min(usableWidth, LAYOUT.contentMaxWidth) - screenPadding * 2);

  return {
    width,
    height,
    fontScale,
    insets,
    isCompact: width < LAYOUT.compactMaxWidth,
    isWide: width >= LAYOUT.wideMinWidth,
    isTabletLike: width >= LAYOUT.tabletMinWidth,
    screenPadding,
    gridGap,
    contentMaxWidth: contentMaxWidth(width),
    formMaxWidth: formMaxWidth(width),
    chatBubbleMaxWidth: chatBubbleMaxWidth(width, screenPadding),
    wardrobeColumns: wardrobeColumnCount(listWidth, gridGap, fontScale),
    keyboardVerticalOffset: insets.top + LAYOUT.headerBarHeight,
    composerMaxHeight: Math.round(120 * Math.min(fontScale, 1.6)),
    tabBarMinHeight: LAYOUT.tabBarBaseHeight + Math.max(insets.bottom, 8) + Math.round(16 * (Math.min(fontScale, 2) - 1)),
  };
}
