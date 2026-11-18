"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.QuickActionBar = QuickActionBar;
const react_native_1 = require("react-native");
const react_i18next_1 = require("react-i18next");
const AccessibleButton_1 = require("../ui/AccessibleButton");
const AccessibleText_1 = require("../ui/AccessibleText");
const QUICK_ACTION_KEYS = ["todayLook", "eventLook", "weekendLook"];
function QuickActionBar({ onSelect, disabled = false }) {
    const { t } = (0, react_i18next_1.useTranslation)();
    return (React.createElement(react_native_1.ScrollView, { horizontal: true, showsHorizontalScrollIndicator: false, contentContainerStyle: styles.row, accessibilityRole: "toolbar" }, QUICK_ACTION_KEYS.map((key) => {
        const label = t(`chat.quickActions.${key}`);
        return (React.createElement(AccessibleButton_1.AccessibleButton, { key: key, variant: "secondary", disabled: disabled, accessibilityLabel: label, accessibilityHint: t("chat.quickActionHint"), onPress: () => onSelect(label), containerStyle: styles.button },
            React.createElement(AccessibleText_1.AccessibleText, { variant: "sm", weight: "medium" }, label)));
    })));
}
const styles = react_native_1.StyleSheet.create({
    row: {
        flexDirection: "row-reverse",
        gap: 8,
        paddingHorizontal: 12,
        paddingVertical: 8,
    },
    button: {
        borderRadius: 20,
    },
});
