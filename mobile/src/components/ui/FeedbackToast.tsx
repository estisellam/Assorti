import { useEffect } from "react";
import { StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";

import { useAccessibility } from "../../accessibility";
import { AccessibleText } from "./AccessibleText";
import { colors, radius, spacing } from "../../theme";

type FeedbackToastProps = {
  message: string | null;
  variant?: "success" | "error";
  durationMs?: number;
  onDismiss: () => void;
};

export const SUCCESS_TOAST_MS = 1800;
export const ERROR_TOAST_MS = 4200;

export function FeedbackToast({
  message,
  variant = "success",
  durationMs,
  onDismiss,
}: FeedbackToastProps) {
  const { palette } = useAccessibility();
  const insets = useSafeAreaInsets();
  const timeout = durationMs ?? (variant === "error" ? ERROR_TOAST_MS : SUCCESS_TOAST_MS);

  useEffect(() => {
    if (!message) {
      return;
    }
    const handle = setTimeout(onDismiss, timeout);
    return () => clearTimeout(handle);
  }, [message, onDismiss, timeout]);

  if (!message) {
    return null;
  }

  return (
    <View
      pointerEvents="none"
      style={[
        styles.toast,
        {
          bottom: Math.max(insets.bottom, spacing.md) + 72,
          backgroundColor: variant === "error" ? palette.text.error : colors.olive,
        },
      ]}
      accessibilityLiveRegion="polite"
    >
      <AccessibleText variant="sm" colorVariant="inverse" style={styles.text}>
        {message}
      </AccessibleText>
    </View>
  );
}

const styles = StyleSheet.create({
  toast: {
    position: "absolute",
    alignSelf: "center",
    maxWidth: "86%",
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
    borderRadius: radius.toast,
    zIndex: 20,
  },
  text: {
    textAlign: "center",
  },
});
