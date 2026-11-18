"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.OutfitRecommendationCard = OutfitRecommendationCard;
const react_native_1 = require("react-native");
const config_1 = require("../../api/config");
const AccessibleImage_1 = require("../ui/AccessibleImage");
const AccessibleText_1 = require("../ui/AccessibleText");
const colors_1 = require("../../theme/colors");
const garmentName_1 = require("../wardrobe/garmentName");
function OutfitRecommendationCard({ outfit, itemsById }) {
    const reasoning = outfit.reasoning_summary ??
        outfit.stylist_notes ??
        outfit.applied_principles?.join(" · ") ??
        "";
    return (React.createElement(react_native_1.View, { style: styles.card, accessibilityRole: "summary" },
        React.createElement(AccessibleText_1.AccessibleText, { variant: "lg", weight: "semiBold", accessibilityRole: "header" }, outfit.name ?? "המלצת לוק"),
        outfit.style_label ? (React.createElement(AccessibleText_1.AccessibleText, { variant: "sm", colorVariant: "secondary", style: styles.meta },
            outfit.style_label,
            outfit.occasion ? ` · ${outfit.occasion}` : "")) : null,
        reasoning ? (React.createElement(AccessibleText_1.AccessibleText, { variant: "md", style: styles.reasoning }, reasoning)) : null,
        React.createElement(react_native_1.View, { style: styles.thumbsRow }, outfit.item_ids.map((itemId) => {
            const item = itemsById[itemId];
            if (!item) {
                return null;
            }
            const name = (0, garmentName_1.garmentDisplayName)(item, "he");
            const uri = (0, config_1.resolveMediaUrl)(item.image_path, (0, config_1.getApiBaseUrl)());
            const alt = `תמונת פריט לבוש: ${name}`;
            return (React.createElement(react_native_1.View, { key: itemId, style: styles.thumbWrap },
                uri ? (React.createElement(AccessibleImage_1.AccessibleImage, { source: { uri }, alt: alt, style: styles.thumb })) : (React.createElement(react_native_1.View, { style: styles.thumbPlaceholder, accessibilityLabel: alt },
                    React.createElement(AccessibleText_1.AccessibleText, { variant: "xs" }, name.slice(0, 1)))),
                React.createElement(AccessibleText_1.AccessibleText, { variant: "xs", numberOfLines: 1, style: styles.thumbLabel }, name)));
        }))));
}
const styles = react_native_1.StyleSheet.create({
    card: {
        backgroundColor: colors_1.colors.surface,
        borderRadius: 12,
        padding: 14,
        marginVertical: 8,
        borderWidth: 1,
        borderColor: colors_1.colors.border,
    },
    meta: {
        marginTop: 4,
        textAlign: "right",
    },
    reasoning: {
        marginTop: 10,
        textAlign: "right",
    },
    thumbsRow: {
        flexDirection: "row-reverse",
        flexWrap: "wrap",
        gap: 10,
        marginTop: 12,
    },
    thumbWrap: {
        width: 88,
        alignItems: "center",
    },
    thumb: {
        width: 72,
        height: 72,
        borderRadius: 8,
    },
    thumbPlaceholder: {
        width: 72,
        height: 72,
        borderRadius: 8,
        backgroundColor: colors_1.colors.button.secondary,
        alignItems: "center",
        justifyContent: "center",
    },
    thumbLabel: {
        marginTop: 4,
        textAlign: "center",
    },
});
