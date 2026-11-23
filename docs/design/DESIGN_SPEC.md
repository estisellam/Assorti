# Assortie — Design Spec (approved direction)

Status: approved by the owner on 2026-11-23, revised the same day after the first implementation review (revision 2). This file is the single source of truth for the web redesign.
Mockups in `docs/design/mockups/` show layout and mood (regenerated for revision 2: no arches, olive-khaki, Adèle portrait, simple profile). **Where a mockup and this spec disagree, this spec wins**
.

Scope: **web client only** (`frontend/`). Do not change `mobile/` or the frozen desktop app.


> ## REVISION 3 — "Quiet luxury" (approved 2026-11-23). OVERRIDES everything below where they conflict.
>
> The owner rejected revision 2 as "too big, not luxurious, fussy". Revision 3 mockups: `01-home.png`, `02-wardrobe.png`, `11-profile.png`, `12-chat.png` (these four are the visual reference for every page). Mockups `03`–`09` show **layout/content only**; restyle them with the rules below.
>
> **Scale & shape**
> - Body 14px Jost; small 12–13px; page title (h1) Cormorant 500 30–34px; section title (h2) Cormorant 500 22px (18px in side rails). Nothing larger anywhere.
> - Buttons 38px high, `border-radius: 2px`, 13px Jost 500, sentence case, letter-spacing .02em. Primary = bordeaux fill; secondary = 1px noir outline; tertiary = underlined text link.
> - Inputs 40px, 1px `--color-input-line`, radius 2px. Search fields may be an underline-only input.
> - Radius 2px for buttons, inputs, garment frames, cards and chips. **No pills** except the small chat suggestion chips (30px, radius 15px).
> - Sections are separated by 1px hairlines and whitespace, not by rounded cards with shadows. No drop shadows. No dashed boxes (except "add your own" chips).
> - Content max-width ~1000px, page padding 48px/64px.
>
> **Navigation**: sidebar 220px, wordmark 24px high, nav items as plain 14px text (36px rows); active item = noir text + 2px bordeaux line on the left. No filled pills, no icons required. Bottom: user name, Log out, Accessibility link.
>
> **Language**: plain English only. Remove all French eyebrows ("le look du jour", "mon profil", "la palette", "nouveautés", "le calendrier", "ma garde-robe" …). The greeting is "Good morning/afternoon/evening, {first name}". Theme options are "Match device / Light / Dark".
>
> **Home** (`01-home.png`): date + weather line (if no weather, date only); h1 greeting; counts on the right; Today's look = row of 3:4 garment frames with captions + Adèle note on the right (avatar 40px, "Adèle / AI stylist", italic serif suggestion, "Wear today" + "Show another look"); two columns "Add a piece" / "Ask Adèle" (underline input + 3 suggestion links); "Your colours" = one 6px stacked bar with a dot legend (real wardrobe colours, muted swatches, not saturated UI blue/pink); "Recently added" row. Hide any section without data.
>
> **Wardrobe** (`02-wardrobe.png`): h1 + counts; underline search, "Filter" (secondary), "Add a piece" (primary); category tabs as text with underline on the active tab and counts; 4-column grid of 3:4 frames; heart icon top-right; "To review" small label top-left; name + category under the image; ⋯ menu for Edit/Delete. No metadata tables on cards.
>
> **Adèle chat** (`12-chat.png`) must feel like a real chat:
> - Header: avatar 36px, "Adèle", "AI stylist · knows your N pieces", "New chat" link.
> - Messages: Adèle on the left with avatar + name + time; user on the right in a noir bubble (white text). `role="log" aria-live="polite"`.
> - Outfit suggestions render inline as a card: title (occasion), garment frames from the user's wardrobe, actions "Save outfit" (primary), "Add to calendar", "Swap a piece".
> - Typing indicator "Adèle is typing…". Suggestion chips above the composer. Composer: "＋" to attach a garment photo, input, "Send" button. Footnote: "Adèle is an AI and can make mistakes."
> - Right rail (240px): `adele-full.jpg` (standing illustration) with caption, then the conversation history list. The empty state (no messages yet) shows the same layout with Adèle's greeting as the first message and 4 starter suggestions.
>
> **Profile** (`11-profile.png`): compact header; sections in a 2-column layout (title + one-line explanation on the left, fields on the right), separated by hairlines: "Personal details", "Style preferences", "Appearance", "Account".
> - **Style preferences**: explanation "Adèle uses these when she suggests outfits. Choose as many as you like, or add your own." Group "Colours you like to wear": a full list of ~18 colours as square chips with a colour dot; selected = 1px noir border + bold + ✓, `aria-pressed`. A dashed "add your own" chip lets the user type any colour name and add it. Group "Styles that feel like you": ~10 styles + "+ Add your own". "More options" reveals brands and occasions, also with add-your-own. One "Save preferences" button.
> - Custom values must persist: check the backend profile/preferences schema; if it only accepts a fixed enum, extend it to accept user-defined strings (trimmed, max 40 chars, max 30 per list, deduplicated case-insensitively), with an Alembic migration if needed and a backend test.
>
> **Adèle images**: `adele-avatar.jpg` only as the small circular avatar; `adele-full.jpg` for the chat rail, onboarding and large empty states; `adele-portrait.jpg` where a medium square image is needed.
>
> **Accessibility** (unchanged target WCAG 2.1 AA): primary controls 38–40px; every target at least 24×24px; text contrast ≥ 4.5:1; visible focus; colour never the only signal (selected chips also get ✓ and bold).

---

## 1. Brand

- **Name:** Assortie (French: "matched, coordinated", feminine form). Always written `Assortie`, never "Assorti" or "Assorté" in UI text.
- **Feeling:** Parisian, feminine, quietly luxurious. Restraint over decoration. Generous white space. No emoji in UI chrome.
- **Voice:** warm, short, confident. Small French touches only as decorative eyebrows (e.g. *le look du jour*, *ma garde-robe*, *le calendrier*); every functional label stays in plain English.
- **Stylist name:** Adèle.

## 2. Logo (option A3 — "noir, signed in rose")

Files in `frontend/public/brand/`:

| File | Use |
|---|---|
| `assortie-wordmark.svg` | Header/sidebar logo, light mode. Noir name, rose arch over the i. |
| `assortie-wordmark-evening.svg` | Same, evening mode (ivory name, light-rose arch). |
| `assortie-app-icon.svg`, `app-icon-180/192/512.png` | PWA / apple-touch icons, web manifest. |
| `assortie-app-icon-evening.svg` | Optional dark icon. |
| `favicon.svg`, `favicon-32.png` | Browser tab. |
| `adele-avatar.jpg` (512²) | Adèle's face crop, shown in a circle (32–72px) next to her notes and in the chat header. Decorative: `alt=""` next to her visible name. |
| `adele-portrait.jpg` (900²) | Head and shoulders, for the Adèle chat empty state / intro. |
| `adele-full.jpg` | Half-body, for onboarding and large empty states. |

Adèle is an illustrated character (editorial ink and watercolour). Never replace her with a photo. Wherever she first appears, and in the chat header, label her "Adèle · AI stylist" (AI disclosure). The old `adele.svg` and the blank placeholder files under `desktop/` and `mobile/` must not be used.

Rules:
- The logo is an image: `<img src="/brand/assortie-wordmark.svg" alt="Assortie">` (or inline SVG with `role="img" aria-label="Assortie"`). Swap file by colour scheme (`<picture>` with `prefers-color-scheme`, plus the manual evening toggle).
- Minimum wordmark height 24 px. Below that, use the app icon.
- Clear space around the logo ≥ the height of the letter "o".
- Do not recolour, stretch, add shadows, or re-type the logo in a font.
- The circled "A" monogram placeholder in the current sidebar is replaced by the wordmark alone.

## 3. Colour tokens

Implement as CSS custom properties in one tokens file (`frontend/src/styles/tokens.css`), consumed everywhere. No hard-coded hex values in components.

### Light (default)

| Token | Hex | Use |
|---|---|---|
| `--color-bg` | `#FAF6F1` | Page background (porcelain) |
| `--color-surface` | `#FFFDFA` | Cards, panels, inputs (paper) |
| `--color-tile` | `#EFE9E3` | Garment frames, active nav pill (linen) |
| `--color-line` | `#EADFD8` | Hairlines, card borders (decorative only) |
| `--color-text` | `#2A2224` | Primary text (noir) |
| `--color-text-2` | `#4A3F42` | Secondary text |
| `--color-muted` | `#6E6265` | Captions, meta (5.4:1 on bg) |
| `--color-accent` | `#6E2637` | Primary buttons, links, eyebrows (bordeaux) |
| `--color-accent-hover` | `#4F1A27` | Hover/pressed |
| `--color-on-accent` | `#FFFDFA` | Text on accent |
| `--color-olive` | `#4A4B33` | Dark olive-khaki: selected tab/segment background, "worn" check |
| `--color-olive-tint` | `#ECEAE0` | Adèle note background (warm greige, not lime) |
| `--color-olive-deco` | `#7C7A5C` | Decorative only, never text |
| `--color-rose` | `#B8646C` | Logo arch, small decorative accents, dashed "+ look" outline |
| `--color-chip` | `#FBF4F1` | Chip background |
| `--color-chip-line` | `#E3D3CC` | Chip border (chip text carries the meaning) |
| `--color-input-line` | `#8C7D7F` | Input/control borders (3.9:1, meets WCAG 1.4.11) |
| `--color-focus` | `#6E2637` | Focus ring |

### Evening mode

Activated by `prefers-color-scheme: dark` **and** a manual three-way setting (System / Day / Evening) stored per user (localStorage is fine for beta). Light is the default: research shows light backgrounds read better for most people; evening is an option, not the brand.

| Token | Hex |
|---|---|
| `--color-bg` | `#1E1719` |
| `--color-surface` | `#2A2124` |
| `--color-tile` | `#EFE9E3` (stays light so garments stay true to colour) |
| `--color-line` | `#3D3034` |
| `--color-text` | `#F3EAE4` |
| `--color-text-2` | `#E0D4D0` |
| `--color-muted` | `#BFB1AE` |
| `--color-accent` (links, eyebrows) | `#E3A1A6` |
| `--color-accent-hover` | `#F0C3C6` |
| `--color-button-bg` (primary button) | `#8C3247` with text `#F3EAE4` (6.6:1) |
| `--color-nav-active` | `#3A2C30` |
| `--color-olive` | `#4A4B33` with text `#F3EAE4` |
| `--color-olive-tint` | `#2E2D24` |
| `--color-rose` | `#E3A1A6` |
| `--color-chip` / `--color-chip-line` | `#33282B` / `#4A3B3F` |
| `--color-input-line` | `#7A6A6D` |

In light mode the primary button uses `--color-accent`; in evening mode it uses `--color-button-bg`. Define a `--color-button-bg` token in both modes to keep components simple.

## 4. Typography

Self-host fonts (privacy, no Google requests): `@fontsource/cormorant-garamond` and `@fontsource/jost` (both OFL).

| Role | Font | Size / weight |
|---|---|---|
| Page title (h1) | Cormorant Garamond 500 | 44 px desktop, 32–36 px phone, line-height 1.05 |
| Section title (h2) | Cormorant Garamond 500 | 26–30 px |
| Eyebrow (French, decorative) | Cormorant Garamond italic 500 | 16–18 px, `--color-accent` |
| Body / UI | Jost 400 | 15–16 px, line-height 1.5–1.6 |
| Labels, buttons | Jost 500 | 14–15 px |
| Captions | Jost 400 | 12–13 px, `--color-muted` (never below 12 px) |

Cormorant is a display face: never use it below 16 px.

## 5. Shape, spacing, components

- **NO ARCHES.** The owner rejected arch-shaped tiles. Garments sit in editorial portrait frames: aspect ratio 3:4, `border-radius: 6px` (3px for thumbnails under 40px), `--color-tile` background, garment centred with generous padding. Same frame everywhere (wardrobe, look of the day, calendar thumbnails, outfit cards).
- Card radius 20–24 px, flat surface + 1px `--color-line` border, no gradients, at most a very soft shadow; inputs and buttons fully rounded (999 px). Spacing scale 4/8/12/16/20/24/32/40/56.
- **Buttons:** primary (accent fill), secondary (surface + `--color-input-line` border), text link. Min height 44 px.
- **Chips / filters:** pill, 44 px tall hit area; selected = olive fill + on-olive text, with `aria-pressed="true"`.
- **Category tabs:** selected tab olive.
- **Adèle note:** olive-tint panel with Adèle's avatar (`frontend/public/brand/adele-avatar.jpg`, in a 44–72px circle) on the left, eyebrow "Adèle" in italic serif, then a concrete suggestion about today's look (never a generic quote).
- **Nav:** desktop left sidebar (Home, Wardrobe, Outfits, Calendar, Adèle; profile at the bottom; active item = tile-coloured pill with `aria-current="page"`). Phone bottom bar: Home, Wardrobe, camera button (centre, accent, "Add a piece from a photo"), Calendar, Adèle.
- Icons: 1.5 px stroke line icons, 18–22 px, `aria-hidden="true"` when next to a text label.
- Motion: subtle (150–250 ms ease); everything respects `prefers-reduced-motion: reduce`.
- **No flat-lay** collage for the daily look: show looks as a row/grid of garment frames.

## 6. Screens (see mockups)

1. **Home** (`01-home`, `05-phone-home`): greeting "Bonjour, {first name}" with date and weather; *le look du jour* with garment frames, Adèle note, "Wear today" / "Another idea"; Add a piece card with privacy microcopy; pieces to review; Ask Adèle; colour palette of the wardrobe; recently added.
2. **Wardrobe** (`02-wardrobe`): search, Filter, sort; category tabs; "Dress for" occasion chips; grid of garment cards with favourite (heart) button and "To review" badge.
3. **Calendar** (`03-calendar`, `06-phone-calendar`): see section 8.
4. **First visit / empty wardrobe** (`08-phone-first-visit`): 3 steps, "Photograph your first piece", photo tip, privacy note.
5. **Evening mode** (`04-home-evening`, `07-phone-evening`).

## 7. User photos (backgrounds)

Phone photos often have messy backgrounds. Requirements:
- After upload, remove the background **locally on our server** (no third-party API): e.g. `rembg` (MIT) with a small model (`u2netp` or `isnet-general-use`), run off the request thread.
- Keep **both** the original and the cleaned PNG. Show the cleaned version in the garment frame by default; provide a per-item toggle "Show original photo".
- If removal fails or the result is poor (e.g. almost empty mask), fall back to the original image centre-cropped to the tile ratio, and flag nothing scary to the user.
- Never send user photos anywhere else. Update the privacy microcopy accordingly.

## 8. Calendar (new feature)

Purpose: plan looks for days and events, and remember what was worn.
- **Month view** (desktop default) and **week strip** (phone default). Week starts on Sunday (Israel). Today has a filled bordeaux circle; selected day a 2 px bordeaux border.
- Each day can hold: zero or more **events** (title, optional time and place) and at most one **look** (ordered list of wardrobe items), with state `planned` or `worn`.
- Day cell shows: date, first event title (ellipsis), up to 3 arch thumbnails of the look; ✓ in olive when worn; a dashed rose "+ look" pill when the day has an event but no look.
- **Day panel** (desktop right side / phone card): weekday + date eyebrow, event title, time and place, weather if available, the look as arch tiles, Adèle suggestion, actions "Change look" and contextual Adèle action, list "Coming up without a look" with "Ask Adèle".
- Actions: "Plan a look" (pick a date, then choose items or a saved outfit, or ask Adèle); mark as worn; remove.
- Monthly insight line: looks worn this month, most-worn piece, pieces not yet worn.
- **External calendar sync** ("Connect your calendar") is **out of scope for the beta**: hide the button or show it disabled with "Coming soon". Manual events only.
- Accessibility: month grid as a real `<table>` with a visually hidden caption and `<th scope="col">` weekday headers; each day is a `<button>` whose `aria-label` reads e.g. "Thursday 26 November, Anniversary dinner, look planned"; selected day `aria-pressed="true"`; arrow-key navigation between days; prev/next month buttons with labels.

## 9. Accessibility (target WCAG 2.1 AA, Israeli IS 5568)

- Contrast: text ≥ 4.5:1 (large text ≥ 3:1); control borders and focus indicators ≥ 3:1. The tokens above already comply; do not introduce new colours without checking.
- Visible focus on every interactive element: `outline: 2px solid var(--color-focus); outline-offset: 2px` (in evening mode use `--color-accent`).
- Touch targets ≥ 44 × 44 px.
- Colour is never the only signal (selected chips also change weight/fill and set `aria-pressed`; worn days have a ✓ icon plus label text).
- One `<h1>` per page, logical heading order, landmarks (`header`, `nav`, `main`, `aside`), skip link "Skip to content".
- All images have alt text (garment name); decorative SVGs `aria-hidden="true"`.
- Forms: visible labels, errors in text linked with `aria-describedby`.
- Respect `prefers-reduced-motion`; no auto-playing motion.
- No accessibility overlay widgets.
- Add an **Accessibility statement** page (route `/accessibility`, linked in the footer and the sidebar) containing: conformance target (WCAG 2.1 AA / IS 5568), what was checked, known limitations, date of last review, and an accessibility contact (placeholder email `accessibility@example.com` for the owner to replace; do not invent a real person).

## 10. Small fixes to include

- **Birth date:** the profile field must be optional and empty by default (no pre-filled date). Use a friendly picker: three selects (day, month, year) or a native date input with clear label "Birth date (optional)" and a "Clear" action.
- **Account ID:** remove any visible internal account/user ID from the UI.
- Replace every remaining "Assorti"/"Assorté" string in the web UI and `<title>` with "Assortie".

## 11. Luxury rules (revision 2 — mandatory)

The first implementation looked dated and "SaaS-like". These rules fix that:
1. **No gradients and no translucent dark panels anywhere in light mode.** No `linear-gradient`, `radial-gradient` or `rgba(…)` dark backgrounds in components (the old dark theme left many in `*.module.css`: ProfileHeader, ChangePasswordCard, ChatWindow, ChatMessage, OutfitsEmptyState, Card…). Surfaces are `--color-surface` or `--color-bg`. Remove the radial blobs on `body`. Add an automated guard (a small test or script run in CI) that fails if any `frontend/src/**/*.css` contains `gradient(` or a hard-coded `rgba(`/hex colour outside `styles/tokens.css`.
2. **No all-caps, letter-spaced labels.** Buttons, eyebrows and section titles use sentence case. Eyebrows are Cormorant italic (e.g. *ma garde-robe*), section titles Cormorant 500. Small caps only for tiny metadata if ever.
3. **Calm hierarchy:** one primary action per screen area; secondary actions as text links or an overflow (⋯) menu. Edit/Delete on wardrobe cards move into a ⋯ menu shown on hover/focus (always reachable by keyboard).
4. **Show only what exists:** hide empty categories, empty stats and empty sections, or show one friendly empty state.
5. **Dashboard = Home, not a control panel:** no wardrobe filters, colour pickers or big search on Home; no bell/hamburger icons duplicating the sidebar. Home content and order follow mockup `01-home.png`: greeting, look of the day + Adèle note, add a piece, pieces to review, ask Adèle, colour palette, recently added.
6. **Profile is short** (mockup `11-profile.png`): compact header (avatar, name, email, Change photo); "About you" (first name, last name optional, city for weather, birth date optional); "Your style" (selected colours and styles summary + "Edit style" opening the full chip lists incl. brands); "Appearance" (System/Day/Evening); "Account" rows (email, password, delete account). Remove phone, bio, account-information card, wardrobe statistics, recent activity and the "member" badge from Profile.
7. **Text contrast everywhere ≥ 4.5:1**, including chat bubbles (the assistant bubble currently renders dark text on a dark panel), empty-state captions and form labels.
8. **Logo:** `assortie-wordmark.svg` in the sidebar at 32–36px height, left-aligned with the nav, not floating in empty space.
