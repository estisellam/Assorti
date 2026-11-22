# Assorti web — design directions (Phase 3.5-direction)

**Owner: pick one (A, B, or C), or a combination such as "A with C's top navigation".**
Phase 3.5b-2 then applies the direction you choose to every web screen and rewrites the
Phase 3.5a tokens (`frontend/src/styles/global.css`) to match.

## How to view

- Open `docs/design/index.html` in a browser, or open each page directly:
  - `direction-a-quiet-luxury.html`
  - `direction-b-refined-dark.html`
  - `direction-c-atelier-editorial.html`
- Each page stacks four views: design system, dashboard, wardrobe, garment review. Add
  `?view=system`, `?view=dashboard`, `?view=wardrobe` or `?view=review` to show one view on its
  own. Resize the window to see the phone layout (below 760px wide).
- Screenshots are in `docs/design/screenshots/`, named `<a|b|c>-<view>-<laptop|phone>.png`.
  Laptop is 1440px wide, phone is 390px wide at 2× resolution. All are full-page captures.
- All three pages come from `docs/design/build_directions.py`, so the markup and synthetic data
  are identical and only the design differs. Garment "photos" are original flat SVG drawings,
  not real photos. Fonts load from Google Fonts and fall back to system fonts when offline.

## What changes in every direction (your feedback)

| Feedback | What the directions do |
| --- | --- |
| Far too dark | A and C are light. B stays dark but uses soft charcoal (#1B1A19) with three visible surface levels, not near-black. |
| Everything oversized | Page titles are 30–34px (25–28px on phone), section titles 15.5–16px, body 15px. Controls are 40px tall (34px small), down from 48px. The search box is 340px max, not full width. |
| Too much letter-spaced uppercase | Sentence case everywhere. No uppercase labels, no wide letter-spacing. |
| Incoherent palette (blush + olive + red) | One accent per direction (bronze, champagne, or bordeaux). Neutrals do most of the work. Success, warning, and error colors are muted to match. |
| Weak card contrast | Image tiles get a distinct tone from the page; cards get hairline borders. In B, elevation comes from surface lightness. |
| Empty space on the dashboard | The dashboard is built around useful blocks with no dead rail. |
| Filters on the home screen | Removed. Filtering lives only on the Wardrobe page (a "Filter" button plus category tabs). |
| Technical account ID on profile | Not shown in any direction. 3.5b-2 removes it from the profile screen. |
| Stiff, mannequin-like figure | Dropped from the dashboard. See "The figure" below. |

### Dashboard rethink (same in all three)

1. **Greeting** with the date, plus a quiet "48 pieces · 12 outfits" summary instead of stat cards.
2. **Today's look**: a suggested outfit (4 pieces), the weather, a one-line note from Adèle, and
   *Wear today* / *Another idea* buttons. This is the main block.
3. **Add a piece**: "Add from a photo" drop area (the photo-first flow) plus "Add without a photo".
4. **Pieces to review**: a single row linking to items whose AI details still need checking.
5. **Ask Adèle**: an input that opens the stylist, with two suggestion chips.
6. **Recently added**: the last 6 pieces. On phone this row scrolls sideways.

Today's look needs only existing features: the rule-based outfit engine and the recommendations
API. If there's no weather source, 3.5b-2 hides the weather instead of faking it.

### The figure

Dropped in all three directions. A line-drawn figure can't hold up next to real garment photos in
a premium interface, and the dashboard is more useful showing the clothes themselves. The 3.5b-1
`WomanOutline` component stays in the codebase (nothing deleted) in case a commissioned
illustration replaces it later (see OWNER_DECISIONS.md).

### Garment review modal (same in all three)

- Photo on the left (on top on phone), with an "Analysis complete" status and "Replace photo".
- Short intro: "We filled these in from your photo. Change anything that looks off."
- Two-column fields: category, type, silhouette, material, main color with swatch, formality.
- A low-confidence field shows a small amber "Not sure — please check" note instead of a percentage.
- Other colors, seasons and occasions are toggle chips.
- The footer stays visible: *Cancel* plus a primary *Save to wardrobe*. On phone the modal is a
  full-width sheet and the save button fills the width.

## The three directions

### A — Quiet luxury light

Warm ivory page (#F7F3EC), paper-white cards, linen image tiles, near-black ink (#1D1B18), and
one **bronze** accent (#8A6642) used only for links, the Adèle label and small highlights. Primary
buttons are ink-black. Headlines use Cormorant Garamond (a refined serif) at modest sizes; the
interface uses Inter. Rounded but not soft (8 / 14px radii), very light shadows.

- **Feels like:** a heritage luxury house's own site; calm, warm, timeless.
- **Strengths:** the most clearly "premium fashion". Warm neutrals flatter clothing photos (camel,
  cream and denim all look good on it). Highest readability. It changes the current dark UI the
  most, which addresses the "too dark" feedback directly.
- **Risks:** a serif headline plus ivory can look traditional if overused. 3.5b-2 must keep serif
  to page titles only. Users' real photos with grey or white backgrounds will sit on warm tiles.

### B — Refined dark

Soft charcoal page (#1B1A19) with three elevation steps (cards #242321, tiles #47433E, modal
#2A2826), warm parchment text (#F1ECE4), and one **champagne** accent (#D2B47C) for the primary
button and highlights. Newsreader serif headlines (light weight), Manrope interface.

- **Feels like:** an evening boutique; intimate, rich.
- **Strengths:** closest to today's look, so the smallest jump for anyone who liked the dark
  theme. Clothing colors stand out. Fixes the actual problems of the current dark UI (pure black,
  no elevation, mixed accents).
- **Risks:** you said the current UI is far too dark, and B is still a dark UI. Very dark garments
  (black trousers, navy) have less contrast on dark tiles; real photos with white backgrounds will
  look like bright boxes. More work to keep text contrast accessible.

### C — Atelier editorial (my alternative)

Gallery white (#FFFFFF) with soft stone tiles (#F3F2EF), ink text (#141414), and one deep
**bordeaux** accent (#6E2637) used for the review badge, favorites and the Adèle label. Inter
Tight headlines (a crisp sans with slightly tight tracking), Inter interface, near-square corners
(2–4px), no card shadows. **Navigation moves to a slim top bar on laptop**, so the content gets the
full width. Today's look runs edge-to-edge without a card around it, like a magazine spread.

- **Feels like:** a modern flagship store's website or a fashion magazine.
- **Strengths:** the most modern and image-led. The neutral white works with any photo
  background. The sans-serif type keeps it light and international. The top bar frees about 230px
  for the clothes.
- **Risks:** without care it can look sparse or generic. Its personality comes from photography
  and the bordeaux accent. The top bar holds 4 sections comfortably but has less room to grow than
  a sidebar.

## Side by side

| | A — Quiet luxury light | B — Refined dark | C — Atelier editorial |
| --- | --- | --- | --- |
| Background | Warm ivory | Soft charcoal | White + stone |
| Accent | Bronze | Champagne | Bordeaux |
| Headline font | Cormorant Garamond (serif) | Newsreader (serif) | Inter Tight (sans) |
| Interface font | Inter | Manrope | Inter |
| Corners | 8 / 14px | 10 / 16px | 2–4px |
| Laptop navigation | Sidebar | Sidebar | Top bar |
| Phone navigation | Bottom tab bar | Bottom tab bar | Bottom tab bar |
| Change from today | Large | Small–medium | Large |
| Fit with real photos | Very good | Fair (bright-background photos stand out) | Excellent |
| Answers "too dark" | Fully | Partly | Fully |

**My recommendation: A**, optionally with C's top navigation on laptop. A answers every point of
your feedback, is the most clearly "luxurious and calm", and works well with real clothing photos.
C is a strong alternative if you prefer a more modern, less traditional feel. Choose B only if
staying dark matters more than the feedback about darkness.

## After you choose (Phase 3.5b-2)

- Rewrite the 3.5a tokens in `frontend/src/styles/global.css` to the chosen palette, type scale,
  radii and control height. Keep the token names so components update automatically, and remove
  the blush/olive tokens that are no longer used.
- Restyle the shared components (Button, Input, Select, Modal, Card, Badge, Toast), then every
  screen: dashboard (new layout, filters removed), wardrobe, review modal, outfits, stylist,
  profile (remove the account ID), login and register.
- Phone layout: bottom tab bar under 760px.
