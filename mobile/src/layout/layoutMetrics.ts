/** Width-driven layout math. No device-name checks. */

export const LAYOUT = {
  compactMaxWidth: 360,
  wideMinWidth: 428,
  tabletMinWidth: 768,
  minWardrobeTile: 152,
  maxWardrobeColumns: 4,
  minWardrobeColumns: 1,
  formMaxWidth: 440,
  contentMaxWidth: 720,
  chatBubbleMax: 420,
  headerBarHeight: 52,
  tabBarBaseHeight: 52,
  chipMinHeight: 44,
  buttonMinHeight: 48,
  thumbMin: 72,
  avatarSm: 32,
  avatarMd: 48,
  avatarLg: 88,
  imageWardrobeAspect: 3 / 4,
} as const;

export function screenPaddingForWidth(width: number): number {
  if (width >= LAYOUT.tabletMinWidth) {
    return 24;
  }
  if (width >= LAYOUT.wideMinWidth) {
    return 20;
  }
  return 16;
}

export function wardrobeColumnCount(availableWidth: number, gap: number, fontScale = 1): number {
  const inner = Math.max(0, availableWidth);
  const tileWidth = LAYOUT.minWardrobeTile * Math.max(1, Math.min(fontScale, 2));
  const columns = Math.floor((inner + gap) / (tileWidth + gap));
  return Math.min(LAYOUT.maxWardrobeColumns, Math.max(LAYOUT.minWardrobeColumns, columns || LAYOUT.minWardrobeColumns));
}

export function chatBubbleMaxWidth(width: number, screenPadding: number): number {
  const usable = Math.max(0, width - screenPadding * 2);
  return Math.min(LAYOUT.chatBubbleMax, Math.round(usable * 0.86));
}

export function contentMaxWidth(width: number): number {
  return Math.min(width, LAYOUT.contentMaxWidth);
}

export function formMaxWidth(width: number): number {
  return Math.min(width, LAYOUT.formMaxWidth);
}
