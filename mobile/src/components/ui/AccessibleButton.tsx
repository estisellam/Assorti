import type { ReactNode } from "react";
import { useContext, useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Pressable,
  PressableProps,
  StyleProp,
  StyleSheet,
  ViewStyle,
} from "react-native";

import { AccessibilityContext } from "../../accessibility/AccessibilityContext";
import { expandHitSlop } from "../../accessibility/hitSlop";
import { standardPalette } from "../../accessibility/themes";
import { getLocaleDirection } from "../../locales";
import { MIN_TOUCH_TARGET } from "../../theme/typography";

export type AccessibleButtonVariant = "primary" | "secondary";

export interface AccessibleButtonProps extends Omit<PressableProps, "children"> {
  accessibilityLabel: string;
  accessibilityHint: string;
  children: ReactNode;
  variant?: AccessibleButtonVariant;
  disabled?: boolean;
  containerStyle?: StyleProp<ViewStyle>;
}

function getHitSlop(
  width: number | undefined,
  height: number | undefined,
): PressableProps["hitSlop"] {
  return expandHitSlop(width ?? MIN_TOUCH_TARGET, height ?? MIN_TOUCH_TARGET);
}

export function AccessibleButton({
  accessibilityLabel,
  accessibilityHint,
  children,
  variant = "primary",
  disabled = false,
  containerStyle,
  style,
  onPress,
  ...rest
}: AccessibleButtonProps) {
  const [isFocused, setIsFocused] = useState(false);
  const a11y = useContext(AccessibilityContext);
  const { i18n } = useTranslation();
  const palette = a11y?.palette ?? standardPalette;
  const highlightStyle = a11y?.getInteractiveHighlightStyle?.() ?? {};
  const flexDirection: ViewStyle["flexDirection"] =
    getLocaleDirection(i18n.language) === "rtl" ? "row-reverse" : "row";

  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={accessibilityLabel}
      accessibilityHint={accessibilityHint}
      accessibilityState={{ disabled }}
      disabled={disabled}
      onPress={onPress}
      onFocus={() => setIsFocused(true)}
      onBlur={() => setIsFocused(false)}
      hitSlop={getHitSlop(undefined, MIN_TOUCH_TARGET)}
      style={({ pressed }) => {
        const variantStyle =
          variant === "primary"
            ? { backgroundColor: disabled ? palette.button.primaryDisabled : palette.button.primary }
            : { backgroundColor: palette.button.secondary };
        const base = [
          styles.base,
          { flexDirection },
          variantStyle,
          disabled ? styles.disabled : null,
          pressed && !disabled ? styles.pressed : null,
          isFocused && !disabled
            ? { borderWidth: palette.focus.outlineWidth, borderColor: palette.focus.outline }
            : null,
          a11y?.preferences.highlightInteractive ? highlightStyle : null,
          containerStyle,
        ];
        const custom = typeof style === "function" ? style({ pressed }) : style;
        return [...base, custom];
      }}
      {...rest}
    >
      {children}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  base: {
    minHeight: MIN_TOUCH_TARGET,
    minWidth: MIN_TOUCH_TARGET,
    paddingHorizontal: 20,
    paddingVertical: 12,
    borderRadius: 8,
    alignItems: "center",
    justifyContent: "center",
  },
  pressed: {
    opacity: 0.88,
    transform: [{ scale: 0.98 }],
  },
  disabled: {
    opacity: 0.72,
  },
});
