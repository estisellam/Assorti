import type { ReactNode } from "react";
import { StyleSheet, View, type StyleProp, type ViewStyle } from "react-native";

import { useLayout } from "../../hooks/useLayout";

type ScreenContentProps = {
  children: ReactNode;
  maxWidth?: number;
  style?: StyleProp<ViewStyle>;
};

export function ScreenContent({ children, maxWidth, style }: ScreenContentProps) {
  const layout = useLayout();
  const cap = maxWidth ?? layout.contentMaxWidth;
  return (
    <View style={[styles.outer, { paddingHorizontal: layout.screenPadding }]}>
      <View style={[styles.inner, { maxWidth: cap, width: "100%" }, style]}>{children}</View>
    </View>
  );
}

const styles = StyleSheet.create({
  outer: {
    flex: 1,
    alignItems: "center",
  },
  inner: {
    flex: 1,
    alignSelf: "center",
  },
});
