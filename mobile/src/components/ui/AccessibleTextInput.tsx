import { TextInput, type TextInputProps } from "react-native";
import { useTranslation } from "react-i18next";

import { useAccessibility } from "../../accessibility";
import { expandHitSlop } from "../../accessibility/hitSlop";
import { getLocaleDirection } from "../../locales";

export interface AccessibleTextInputProps extends TextInputProps {
  label: string;
  hint?: string;
}

export function AccessibleTextInput({
  label,
  hint,
  style,
  allowFontScaling = true,
  ...rest
}: AccessibleTextInputProps) {
  const { i18n } = useTranslation();
  const { getInputStyle, preferences, textScale, palette } = useAccessibility();
  const direction = rest.textAlign
    ? rest.textAlign === "right"
      ? "rtl"
      : "ltr"
    : getLocaleDirection(i18n.language);
  const align = rest.textAlign ?? (direction === "rtl" ? "right" : "left");

  return (
    <TextInput
      accessibilityLabel={label}
      accessibilityHint={hint}
      allowFontScaling={allowFontScaling}
      maxFontSizeMultiplier={preferences.increasedTextSize ? textScale * 2 : 2}
      hitSlop={expandHitSlop(undefined, 44)}
      placeholderTextColor={palette.text.secondary}
      textAlign={align}
      style={[
        getInputStyle(),
        {
          writingDirection: direction,
          textAlign: align,
        },
        style,
      ]}
      {...rest}
    />
  );
}
