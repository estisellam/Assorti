"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.expandHitSlop = expandHitSlop;
const types_1 = require("./types");
/**
 * Expands the touch target to at least 44×44pt without changing visual size.
 */
function expandHitSlop(visualWidth, visualHeight) {
    const width = visualWidth ?? types_1.MIN_HIT_AREA;
    const height = visualHeight ?? types_1.MIN_HIT_AREA;
    const padX = Math.max(0, (types_1.MIN_HIT_AREA - width) / 2);
    const padY = Math.max(0, (types_1.MIN_HIT_AREA - height) / 2);
    if (padX === 0 && padY === 0) {
        return undefined;
    }
    return { top: padY, bottom: padY, left: padX, right: padX };
}
