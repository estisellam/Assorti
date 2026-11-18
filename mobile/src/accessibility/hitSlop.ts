import type { Insets } from "react-native";

import { MIN_HIT_AREA } from "./types";

/**
 * Expands the touch target to at least 44×44pt without changing visual size.
 */
export function expandHitSlop(
  visualWidth?: number,
  visualHeight?: number,
): Insets | undefined {
  const width = visualWidth ?? MIN_HIT_AREA;
  const height = visualHeight ?? MIN_HIT_AREA;
  const padX = Math.max(0, (MIN_HIT_AREA - width) / 2);
  const padY = Math.max(0, (MIN_HIT_AREA - height) / 2);
  if (padX === 0 && padY === 0) {
    return undefined;
  }
  return { top: padY, bottom: padY, left: padX, right: padX };
}
