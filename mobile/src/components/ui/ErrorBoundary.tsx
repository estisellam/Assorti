import { Component, type ErrorInfo, type ReactNode } from "react";
import { StyleSheet, View } from "react-native";

import { colors, spacing } from "../../theme";
import { AccessibleText } from "./AccessibleText";

type Props = { children: ReactNode };
type State = { failed: boolean };

export class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false };

  static getDerivedStateFromError(): State {
    return { failed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    if (__DEV__) {
      console.warn("ErrorBoundary", error.message, info.componentStack);
    }
  }

  render(): ReactNode {
    if (this.state.failed) {
      return (
        <View style={styles.wrap} accessibilityRole="alert">
          <AccessibleText variant="md" weight="semiBold">
            Something went wrong. Try again.
          </AccessibleText>
        </View>
      );
    }
    return this.props.children;
  }
}

const styles = StyleSheet.create({
  wrap: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: colors.background,
    padding: spacing.lg,
  },
});
