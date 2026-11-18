# Design System

## Document Information

| Field | Value |
|-------|-------|
| Project Name | Assorti |
| Slogan | Style. Organize. Inspire. |
| Version | 1.0 |
| Status | Planning |
| Last Updated | 2026-07-25 |

---

## Brand Identity

### Brand Personality

Assorti embodies five core personality traits that inform every design decision:

| Trait | Expression |
|-------|------------|
| **Luxury** | Premium materials, generous whitespace, refined details |
| **Minimal** | Clean layouts, essential elements only, no visual clutter |
| **Elegant** | Sophisticated typography, subtle animations, graceful interactions |
| **Modern** | Contemporary patterns, flat design with depth through elevation |
| **AI-powered** | Adèle's presence feels integrated, intelligent, and approachable |

### Brand Voice

- **Tone:** Confident, warm, and knowledgeable — like a trusted personal stylist
- **Language:** Clear and concise; fashion terms used naturally without jargon
- **Adèle's Voice:** Elegant, supportive, and insightful; never condescending

---

## Color Palette

### Primary Colors

| Name | Hex | RGB | Usage |
|------|-----|-----|-------|
| **Black** | `#1A1A1A` | 26, 26, 26 | Primary text, headings, sidebar background |
| **White** | `#FFFFFF` | 255, 255, 255 | Backgrounds, card surfaces, inverse text |
| **Gold** | `#C9A96E` | 201, 169, 110 | Primary accent, CTAs, active states, highlights |
| **Soft Rose** | `#E8C4C4` | 232, 196, 196 | Secondary accent, hover states, Adèle branding |

### Extended Palette

| Name | Hex | Usage |
|------|-----|-------|
| **Charcoal** | `#2D2D2D` | Secondary backgrounds, sidebar hover |
| **Warm Gray** | `#6B6B6B` | Secondary text, placeholders, captions |
| **Light Gray** | `#F5F5F5` | Page backgrounds, input backgrounds |
| **Border Gray** | `#E0E0E0` | Dividers, borders, card outlines |
| **Gold Light** | `#D4BC8A` | Gold hover state, secondary gold accent |
| **Gold Dark** | `#A88B4A` | Gold pressed/active state |
| **Rose Light** | `#F2DCDC` | Rose backgrounds, Adèle chat bubbles (user) |
| **Rose Dark** | `#D4A0A0` | Rose hover state |
| **Success Green** | `#4CAF50` | Success messages, confirmation states |
| **Error Red** | `#E53935` | Error messages, destructive actions |
| **Warning Amber** | `#FFA726` | Warning messages, caution states |
| **Info Blue** | `#42A5F5` | Informational messages, tooltips |

### Semantic Color Mapping

| Purpose | Color |
|---------|-------|
| Primary action | Gold `#C9A96E` |
| Secondary action | Soft Rose `#E8C4C4` |
| Destructive action | Error Red `#E53935` |
| Text primary | Black `#1A1A1A` |
| Text secondary | Warm Gray `#6B6B6B` |
| Background primary | White `#FFFFFF` |
| Background secondary | Light Gray `#F5F5F5` |
| Border | Border Gray `#E0E0E0` |
| Adèle accent | Soft Rose `#E8C4C4` |
| Adèle user bubble | Rose Light `#F2DCDC` |
| Adèle assistant bubble | Light Gray `#F5F5F5` |

---

## Typography

### Font Families

| Role | Font | Fallback | Source |
|------|------|----------|--------|
| **Headings** | Playfair Display | Georgia, serif | Google Fonts / bundled |
| **Body** | Inter | -apple-system, sans-serif | Google Fonts / bundled |
| **Monospace** | JetBrains Mono | Consolas, monospace | Code blocks (if needed) |

### Type Scale

| Name | Font | Size | Weight | Line Height | Usage |
|------|------|------|--------|-------------|-------|
| **Display** | Playfair Display | 36px | 700 | 1.2 | Landing page hero, guest welcome |
| **H1** | Playfair Display | 28px | 700 | 1.3 | Page titles |
| **H2** | Playfair Display | 22px | 600 | 1.3 | Section headings |
| **H3** | Inter | 18px | 600 | 1.4 | Subsection headings, card titles |
| **Body Large** | Inter | 16px | 400 | 1.5 | Primary body text, chat messages |
| **Body** | Inter | 14px | 400 | 1.5 | Standard body text, form labels |
| **Caption** | Inter | 12px | 400 | 1.4 | Timestamps, metadata, helper text |
| **Overline** | Inter | 11px | 600 | 1.4 | Category labels, uppercase tags (letter-spacing: 1.5px) |
| **Button** | Inter | 14px | 600 | 1.0 | Button labels |

### Typography Rules

- Headings always use Playfair Display; body text always uses Inter
- Maximum line length for body text: 680px
- Paragraph spacing: 16px below body paragraphs
- Heading spacing: 24px above, 12px below
- All caps only for overline labels, never for headings or body

---

## Spacing

### Spacing Scale

Based on a 4px grid system:

| Token | Value | Usage |
|-------|-------|-------|
| `space-xs` | 4px | Tight internal padding, icon gaps |
| `space-sm` | 8px | Compact spacing, inline elements |
| `space-md` | 16px | Standard padding, form field gaps |
| `space-lg` | 24px | Section spacing, card padding |
| `space-xl` | 32px | Large section gaps |
| `space-2xl` | 48px | Page section separation |
| `space-3xl` | 64px | Major layout divisions |

### Layout Grid

| Property | Value |
|----------|-------|
| Base grid unit | 4px |
| Content max width | 1200px |
| Sidebar width | 260px |
| Content area padding | 32px (space-xl) |
| Card grid gap | 16px (space-md) |
| Card grid columns | 4 (closet), 3 (outfits), responsive |

---

## Elevation

Assorti uses subtle shadows to create depth without breaking the minimal aesthetic.

| Level | Shadow | Usage |
|-------|--------|-------|
| **Level 0** | none | Flat surfaces, inline elements |
| **Level 1** | `0 1px 3px rgba(0,0,0,0.08)` | Cards, input fields |
| **Level 2** | `0 4px 12px rgba(0,0,0,0.10)` | Dropdowns, popovers, hover cards |
| **Level 3** | `0 8px 24px rgba(0,0,0,0.12)` | Modals, dialogs |
| **Level 4** | `0 16px 48px rgba(0,0,0,0.16)` | Full-screen overlays |

### Border Radius

| Token | Value | Usage |
|-------|-------|-------|
| `radius-sm` | 4px | Tags, badges, small elements |
| `radius-md` | 8px | Buttons, inputs, cards |
| `radius-lg` | 12px | Modals, large cards, image containers |
| `radius-full` | 9999px | Avatars, circular buttons, pills |

---

## Buttons

### Primary Button

| Property | Value |
|----------|-------|
| Background | Gold `#C9A96E` |
| Text | White `#FFFFFF` |
| Border | none |
| Border Radius | 8px (`radius-md`) |
| Padding | 12px 24px |
| Font | Inter 14px, weight 600 |
| Hover | Gold Light `#D4BC8A` |
| Active/Pressed | Gold Dark `#A88B4A` |
| Disabled | Light Gray background, Warm Gray text |
| Min Width | 120px |

### Secondary Button

| Property | Value |
|----------|-------|
| Background | transparent |
| Text | Black `#1A1A1A` |
| Border | 1px solid Border Gray `#E0E0E0` |
| Border Radius | 8px |
| Padding | 12px 24px |
| Hover | Light Gray `#F5F5F5` background |
| Active | Border Gray `#E0E0E0` background |

### Ghost Button

| Property | Value |
|----------|-------|
| Background | transparent |
| Text | Warm Gray `#6B6B6B` |
| Border | none |
| Padding | 8px 16px |
| Hover | Light Gray background |

### Destructive Button

| Property | Value |
|----------|-------|
| Background | Error Red `#E53935` |
| Text | White |
| Hover | Darker red `#C62828` |

### Icon Button

| Property | Value |
|----------|-------|
| Size | 40×40px |
| Background | transparent |
| Icon Color | Warm Gray `#6B6B6B` |
| Hover | Light Gray background, Black icon |
| Border Radius | 8px |

### Button Sizes

| Size | Padding | Font Size | Height |
|------|---------|-----------|--------|
| Small | 8px 16px | 12px | 32px |
| Medium (default) | 12px 24px | 14px | 40px |
| Large | 16px 32px | 16px | 48px |

---

## Cards

### Standard Card

| Property | Value |
|----------|-------|
| Background | White `#FFFFFF` |
| Border | 1px solid Border Gray `#E0E0E0` |
| Border Radius | 12px (`radius-lg`) |
| Padding | 24px (`space-lg`) |
| Shadow | Level 1 |
| Hover Shadow | Level 2 (for interactive cards) |

### Clothing Item Card

| Property | Value |
|----------|-------|
| Width | Flexible (grid-based) |
| Image Area | 1:1 aspect ratio, `radius-lg` top corners |
| Image Fallback | Light Gray background with category icon |
| Title | H3 (18px, weight 600) |
| Metadata | Caption (12px, Warm Gray) — category, color |
| Favorite Icon | Top-right overlay, Gold when active |
| Hover | Level 2 shadow, subtle scale (1.02) |

### Outfit Card

| Property | Value |
|----------|-------|
| Layout | Horizontal thumbnail strip + metadata |
| Thumbnails | Up to 4 item photos, overlapping by 8px |
| Title | H3 |
| Metadata | Caption — item count, occasion |
| Favorite Icon | Top-right overlay |

### Dashboard Stat Card

| Property | Value |
|----------|-------|
| Layout | Large number + label |
| Number | Display or H1 size, Gold color |
| Label | Caption, Warm Gray |
| Background | White with Level 1 shadow |

---

## Inputs

### Text Input

| Property | Value |
|----------|-------|
| Background | White `#FFFFFF` |
| Border | 1px solid Border Gray `#E0E0E0` |
| Border Radius | 8px (`radius-md`) |
| Padding | 12px 16px |
| Font | Inter 14px |
| Placeholder Color | Warm Gray `#6B6B6B` |
| Focus Border | Gold `#C9A96E` |
| Focus Shadow | `0 0 0 3px rgba(201, 169, 110, 0.2)` |
| Error Border | Error Red `#E53935` |
| Height | 44px |

### Textarea

Same as text input with:
- Min height: 100px
- Resize: vertical only

### Select / Dropdown

Same as text input with:
- Chevron icon (right-aligned)
- Dropdown panel: Level 2 shadow, `radius-md`
- Option hover: Light Gray background
- Selected option: Gold text

### Search Input

Text input with:
- Search icon (left-aligned, Warm Gray)
- Left padding increased to 40px
- Clear button (right-aligned, visible when text present)

### Checkbox and Toggle

| Property | Value |
|----------|-------|
| Checkbox size | 20×20px |
| Checked color | Gold `#C9A96E` |
| Toggle track | Light Gray (off), Gold (on) |
| Toggle thumb | White, 16px circle |

### Form Layout

- Label above input, Body size (14px), weight 500
- Required indicator: Gold asterisk
- Error message below input, Caption size, Error Red
- Field spacing: 16px (`space-md`) between fields
- Form section spacing: 32px (`space-xl`)

---

## Sidebar

### Structure

| Property | Value |
|----------|-------|
| Width | 260px |
| Background | Black `#1A1A1A` |
| Text Color | White `#FFFFFF` (primary), Warm Gray (secondary) |
| Position | Fixed left, full height |

### Sidebar Elements

**Logo Area (top):**
- Assorti logo (White + Gold)
- Slogan in Caption size, Warm Gray
- Padding: 24px

**Navigation Items:**
- Height: 44px per item
- Padding: 12px 24px
- Icon: 20px, left-aligned, 12px gap to label
- Active state: Gold left border (3px), Gold text, Charcoal background
- Hover state: Charcoal background
- Font: Inter 14px, weight 500

**Navigation Items List:**
1. Dashboard (home icon)
2. Closet (hanger icon)
3. Outfits (layers icon)
4. Adèle (sparkle icon)
5. Favorites (heart icon)
6. Profile (user icon)
7. Settings (gear icon)

**User Area (bottom):**
- Avatar (32px circle) + display name
- Logout button (ghost style)

---

## Navigation

### Primary Navigation

Sidebar-based navigation (see Sidebar section). Only one primary section active at a time.

### Breadcrumbs

Used on detail pages (item detail, outfit detail):

| Property | Value |
|----------|-------|
| Font | Caption (12px) |
| Separator | `/` in Warm Gray |
| Current page | Black, weight 600 |
| Links | Warm Gray, hover Gold |

Example: `Closet / Tops / Blue Linen Shirt`

### Tab Navigation

Used within sections (e.g., closet filters, settings tabs):

| Property | Value |
|----------|-------|
| Tab height | 40px |
| Active indicator | 2px Gold bottom border |
| Active text | Black, weight 600 |
| Inactive text | Warm Gray |
| Hover | Black text |

### Top Bar (Content Area)

| Property | Value |
|----------|-------|
| Height | 64px |
| Background | White |
| Border bottom | 1px Border Gray |
| Content | Page title (H1) left, action buttons right |
| Padding | 0 32px |

---

## Icons

### Icon System

| Property | Value |
|----------|-------|
| Library | Lucide Icons (or equivalent clean line icons) |
| Style | Outlined, 1.5px stroke |
| Sizes | 16px (inline), 20px (navigation), 24px (standalone) |
| Color | Inherits from parent text color |
| Active/Accent | Gold `#C9A96E` |

### Core Icons

| Icon | Usage |
|------|-------|
| Home | Dashboard |
| Shirt / Hanger | Closet |
| Layers | Outfits |
| Sparkles | Adèle AI |
| Heart | Favorites |
| User | Profile |
| Settings / Gear | Settings |
| Plus | Add actions |
| Search | Search input |
| Filter | Filter controls |
| Edit / Pencil | Edit actions |
| Trash | Delete actions |
| Upload / Camera | Photo upload |
| Chevron | Dropdowns, navigation |
| X / Close | Dismiss, close |
| Check | Confirmation, success |

---

## Animations

### Principles

- Animations are subtle and purposeful — never decorative
- Duration: 150ms (micro), 250ms (standard), 400ms (complex)
- Easing: `ease-out` for entrances, `ease-in` for exits, `ease-in-out` for transitions

### Defined Animations

| Name | Duration | Easing | Usage |
|------|----------|--------|-------|
| **Fade In** | 250ms | ease-out | Page transitions, modal appearance |
| **Fade Out** | 150ms | ease-in | Modal dismissal, element removal |
| **Slide In (Right)** | 300ms | ease-out | Sidebar panels, detail drawers |
| **Slide Up** | 250ms | ease-out | Toast notifications, bottom sheets |
| **Scale In** | 200ms | ease-out | Card hover, popover appearance |
| **Skeleton Pulse** | 1500ms | ease-in-out | Loading placeholders |
| **Spinner** | 800ms | linear | Button loading states, AI thinking |

### Transition Rules

- Page navigation: Fade In (250ms)
- Card hover: Scale 1.02 + Level 2 shadow (200ms)
- Button state changes: Background color (150ms)
- Sidebar active indicator: Left border slide (200ms)
- Adèle typing indicator: Three-dot pulse animation
- No animation on reduced-motion preference (respect OS setting)

---

## Component States

All interactive components support these states:

| State | Visual Treatment |
|-------|-----------------|
| **Default** | Standard appearance per component spec |
| **Hover** | Elevated shadow or background shift |
| **Active/Pressed** | Darker accent or inset appearance |
| **Focus** | Gold focus ring (3px, 20% opacity) |
| **Disabled** | 50% opacity, no pointer events |
| **Loading** | Spinner icon, disabled interaction |
| **Error** | Error Red border/text |
| **Empty** | Centered illustration + message + CTA |

---

## Responsive Behavior

Although Assorti is a desktop application, the layout adapts to window resizing:

| Breakpoint | Width | Behavior |
|------------|-------|----------|
| Compact | < 1024px | Sidebar collapses to icon-only (64px) |
| Standard | 1024–1440px | Full sidebar, 3-column card grid |
| Wide | > 1440px | Full sidebar, 4-column card grid |

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-07-25 | Assorti Team | Initial design system document |
