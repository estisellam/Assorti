"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.default = AccessibilityStatementScreen;
const react_native_1 = require("react-native");
const react_i18next_1 = require("react-i18next");
const AccessibleText_1 = require("../components/ui/AccessibleText");
const accessibility_1 = require("../accessibility");
const colors_1 = require("../theme/colors");
const FEATURE_KEYS = [
    "rtl",
    "screenReader",
    "fontScaling",
    "touchTargets",
    "contrast",
    "images",
    "focus",
];
function AccessibilityStatementScreen() {
    const { t } = (0, react_i18next_1.useTranslation)();
    const { palette } = (0, accessibility_1.useAccessibility)();
    return (React.createElement(react_native_1.SafeAreaView, { style: [styles.safeArea, { backgroundColor: palette.background }] },
        React.createElement(react_native_1.ScrollView, { contentContainerStyle: styles.content, accessibilityRole: "scrollbar" },
            React.createElement(AccessibleText_1.AccessibleText, { variant: "display", weight: "bold", accessibilityRole: "header", style: styles.title }, t("accessibility.statementTitle")),
            React.createElement(Section, { title: t("accessibility.complianceLevel") },
                React.createElement(AccessibleText_1.AccessibleText, { variant: "md", colorVariant: "primary" }, t("accessibility.complianceDescription")),
                React.createElement(AccessibleText_1.AccessibleText, { variant: "sm", colorVariant: "secondary", style: styles.paragraphGap }, t("accessibility.standardReference"))),
            React.createElement(Section, { title: t("accessibility.contactTitle") },
                React.createElement(AccessibleText_1.AccessibleText, { variant: "md" }, t("accessibility.contactName")),
                React.createElement(AccessibleText_1.AccessibleText, { variant: "md", style: styles.paragraphGap }, t("accessibility.contactEmail")),
                React.createElement(AccessibleText_1.AccessibleText, { variant: "md" }, t("accessibility.contactPhone"))),
            React.createElement(Section, { title: t("accessibility.featuresTitle") }, FEATURE_KEYS.map((key) => (React.createElement(react_native_1.View, { key: key, style: styles.featureRow, accessibilityRole: "text" },
                React.createElement(AccessibleText_1.AccessibleText, { variant: "md", style: styles.bullet }, "•"),
                React.createElement(AccessibleText_1.AccessibleText, { variant: "md", style: styles.featureText }, t(`accessibility.features.${key}`)))))),
            React.createElement(AccessibleText_1.AccessibleText, { variant: "sm", colorVariant: "secondary", style: styles.footer }, t("accessibility.lastUpdated")))));
}
function Section({ title, children, }) {
    return (React.createElement(react_native_1.View, { style: styles.section, accessibilityRole: "summary" },
        React.createElement(AccessibleText_1.AccessibleText, { variant: "lg", weight: "semiBold", accessibilityRole: "header" }, title),
        React.createElement(react_native_1.View, { style: styles.sectionBody }, children)));
}
const styles = react_native_1.StyleSheet.create({
    safeArea: {
        flex: 1,
        backgroundColor: colors_1.colors.background,
    },
    content: {
        paddingHorizontal: 20,
        paddingTop: 16,
        paddingBottom: 24,
        backgroundColor: colors_1.colors.background,
        writingDirection: "rtl",
    },
    title: {
        marginBottom: 24,
        textAlign: "right",
    },
    section: {
        marginBottom: 28,
    },
    sectionBody: {
        marginTop: 10,
        gap: 6,
    },
    paragraphGap: {
        marginTop: 8,
    },
    featureRow: {
        flexDirection: "row-reverse",
        alignItems: "flex-start",
        marginBottom: 8,
        gap: 8,
    },
    bullet: {
        minWidth: 16,
        textAlign: "center",
    },
    featureText: {
        flex: 1,
        textAlign: "right",
    },
    footer: {
        marginTop: 8,
        textAlign: "right",
    },
});
