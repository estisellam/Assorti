/** Desktop spacing, radius, and control sizing tokens. */
export const spacing = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
} as const;

export const radius = {
  control: 8,
  toast: 12,
  card: 18,
  empty: 20,
  pill: 24,
} as const;

export const sizing = {
  controlHeight: 48,
  largeControlHeight: 52,
  chipMinHeight: 44,
  headerBarHeight: 56,
  logoHeaderWidth: 206,
  logoHeaderHeight: 54,
  logoCompactWidth: 180,
  logoCompactHeight: 64,
  logoHeroWidth: 280,
  logoHeroHeight: 128,
} as const;

export const layoutTokens = {
  formMaxWidth: 440,
  contentMaxWidth: 720,
  chatBubbleMax: 420,
} as const;
