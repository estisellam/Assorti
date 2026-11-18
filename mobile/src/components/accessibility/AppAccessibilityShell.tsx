import type { ReactNode } from "react";
import { StyleSheet, View } from "react-native";

import { useAccessibility } from "../../accessibility";

type AppAccessibilityShellProps = {
  children: ReactNode;
};

export function AppAccessibilityShell({ children }: AppAccessibilityShellProps) {
  const { palette } = useAccessibility();

  return (
    <View style={[styles.root, { backgroundColor: palette.background }]}>
      {children}
    </View>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
});
