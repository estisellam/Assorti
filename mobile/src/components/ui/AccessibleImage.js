"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.AccessibleImage = AccessibleImage;
const react_native_1 = require("react-native");
function AccessibleImage({ alt, decorative = false, accessible, accessibilityLabel, importantForAccessibility, accessibilityElementsHidden, ...rest }) {
    if (decorative) {
        return (React.createElement(react_native_1.Image, { accessible: false, accessibilityElementsHidden: true, importantForAccessibility: "no", accessibilityLabel: undefined, ...rest }));
    }
    const label = accessibilityLabel ?? alt;
    if (!label.trim()) {
        throw new Error("AccessibleImage requires a non-empty Hebrew alt text for informative images.");
    }
    return (React.createElement(react_native_1.Image, { accessible: accessible ?? true, accessibilityRole: "image", accessibilityLabel: label, importantForAccessibility: importantForAccessibility ?? "yes", style: [styles.image, rest.style], ...rest }));
}
const styles = react_native_1.StyleSheet.create({
    image: {
        resizeMode: "cover",
    },
});
