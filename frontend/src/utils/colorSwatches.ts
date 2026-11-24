// Representative swatch hexes for real garment/style colors. These are
// data-driven (per-user wardrobe colors, or a style-preference colour chip's
// dot), not brand/UI tokens, so they're applied as inline styles rather than
// CSS classes — see docs/design/DESIGN_SPEC.md §11.1's guard, which only
// scans *.css files.
const COLOR_SWATCHES: Record<string, string> = {
  black: "#0B0B0B",
  white: "#F7F7F7",
  gray: "#8A8A8A",
  grey: "#8A8A8A",
  brown: "#6B442E",
  beige: "#C8B79F",
  camel: "#C19A6B",
  ivory: "#F3ECDD",
  red: "#D11F1F",
  orange: "#FF7A1A",
  yellow: "#FFD21F",
  green: "#168A3A",
  olive: "#5C5A3C",
  blue: "#006DFC",
  denim: "#4A6FA5",
  navy: "#001F54",
  purple: "#7B2CBF",
  lilac: "#C9B6E4",
  pink: "#E83E8C",
  rose: "#C98A92",
  bordeaux: "#6E2637",
  gold: "#C8A253",
  silver: "#B8BCC0",
  multi: "#A892B0",
};

export function swatchForColor(colorName: string): string {
  const normalized = colorName.trim().toLowerCase();

  if (COLOR_SWATCHES[normalized]) {
    return COLOR_SWATCHES[normalized];
  }

  const match = Object.keys(COLOR_SWATCHES).find((key) => normalized.includes(key));
  return match ? COLOR_SWATCHES[match] : "#B9ACA8";
}
