"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.AccessibleTextInput = AccessibleTextInput;
const react_native_1 = require("react-native");
const accessibility_1 = require("../../accessibility");
const hitSlop_1 = require("../../accessibility/hitSlop");
function AccessibleTextInput({ label, hint, style, allowFontScaling = true, ...rest }) {
    const { getInputStyle, preferences, textScale, palette } = (0, accessibility_1.useAccessibility)();
    return (React.createElement(react_native_1.TextInput, { accessibilityLabel: label, accessibilityHint: hint, allowFontScaling: allowFontScaling, maxFontSizeMultiplier: preferences.increasedTextSize ? textScale * 2 : 2, hitSlop: (0, hitSlop_1.expandHitSlop)(undefined, 44), placeholderTextColor: palette.text.secondary, style: [getInputStyle(), style], ...rest }));
}
