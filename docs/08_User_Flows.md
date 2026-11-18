# User Flows

## Document Information

| Field | Value |
|-------|-------|
| Project Name | Assorti |
| Version | 1.0 |
| Status | Planning |
| Last Updated | 2026-07-25 |

---

## Flow Conventions

### Notation

- `[Screen]` — A distinct UI screen or view
- `→` — User action or navigation transition
- `{Decision}` — Branching point based on user input or system state
- `(System)` — Automatic system action
- `⚠` — Error or edge case path

### Entry Points

| Entry Point | Description |
|-------------|-------------|
| Application Launch | User opens Assorti for the first time or after closing |
| Deep Link (future) | Direct navigation to a specific screen via URL scheme |

---

## 1. Guest Flow

**Goal:** Allow unregistered visitors to preview Assorti's value before committing to registration.

**Preconditions:** Application is installed; no active user session.

### Flow Steps

```
1. [Guest Landing Screen]
   - Assorti logo and slogan displayed
   - Hero message: "Your wardrobe, reimagined."
   - Two CTAs: "Get Started" (register) and "Explore as Guest"
   - Background: elegant wardrobe illustration

2. User clicks "Explore as Guest"
   → (System) Loads demo data from GET /api/v1/guest/demo

3. [Guest Dashboard]
   - Sample wardrobe stats (12 items, 3 outfits)
   - Sample recent items displayed in read-only cards
   - Sidebar visible but navigation limited
   - Banner: "Create an account to manage your own wardrobe"
   - "Get Started" CTA persistent in top bar

4. User clicks "Closet" in sidebar
   → [Guest Closet View]
   - Sample clothing items displayed (read-only grid)
   - Filter and search disabled
   - Clicking an item shows detail (read-only)
   - "Add Item" button shows registration prompt

5. User clicks "Adèle" in sidebar
   → [Guest Adèle Preview]
   - Sample conversation displayed (pre-written)
   - Input field disabled
   - Message: "Sign up to chat with Adèle about your own wardrobe"

6. {Decision} User wants full access?
   ├── Yes → Navigate to Registration Flow
   └── No → Continue browsing guest content or close app
```

### Exit Points
- Registration (converts to registered user)
- Application close

---

## 2. Registration Flow

**Goal:** Create a new user account with email and password.

**Preconditions:** User is on the Guest Landing Screen or clicked "Get Started" from any guest screen.

### Flow Steps

```
1. [Registration Screen]
   - Assorti logo (top center)
   - Form fields:
     • Display Name (required)
     • Email (required)
     • Password (required, min 8 characters)
     • Confirm Password (required)
   - "Create Account" primary button (Gold)
   - Link: "Already have an account? Log in"
   - Terms acceptance checkbox

2. User fills form and clicks "Create Account"
   → (System) Client-side validation:
     • All fields filled
     • Email format valid
     • Password ≥ 8 characters
     • Passwords match

3. {Decision} Client validation passed?
   ├── No → ⚠ Show inline field errors, remain on screen
   └── Yes → (System) POST /api/v1/auth/register

4. {Decision} Server response?
   ├── 201 Created → (System) Auto-login: POST /api/v1/auth/login
   │   → Store tokens
   │   → [Dashboard] (first-time user, empty wardrobe)
   │   → (System) Show welcome toast: "Welcome to Assorti, {name}!"
   │
   ├── 409 Conflict → ⚠ "An account with this email already exists."
   │   → Link to Login Flow
   │
   └── 422/400 → ⚠ Show server validation errors inline
```

### Post-Registration
- User lands on Dashboard with empty wardrobe
- Optional: Show onboarding tooltip highlighting "Add your first item"

### Exit Points
- Successful registration → Dashboard
- Navigate to Login
- Return to Guest Landing

---

## 3. Login Flow

**Goal:** Authenticate a registered user and grant access to their wardrobe.

**Preconditions:** User has a registered account.

### Flow Steps

```
1. [Login Screen]
   - Assorti logo (top center)
   - Form fields:
     • Email (required)
     • Password (required)
   - "Log In" primary button (Gold)
   - Link: "Don't have an account? Sign up"
   - Link: "Continue as Guest"

2. User fills form and clicks "Log In"
   → (System) Client-side validation (fields not empty)

3. {Decision} Client validation passed?
   ├── No → ⚠ Show inline field errors
   └── Yes → (System) POST /api/v1/auth/login

4. {Decision} Server response?
   ├── 200 OK → Store access + refresh tokens
   │   → (System) GET /api/v1/dashboard (load initial data)
   │   → [Dashboard]
   │
   ├── 401 Unauthorized → ⚠ "Invalid email or password."
   │   → Remain on login screen
   │
   └── 500/Network Error → ⚠ "Unable to connect. Please check your connection."
       → Retry button displayed

5. (System) Token management:
   - Access token stored in memory
   - Refresh token stored securely
   - Auto-refresh before expiry
   - On refresh failure → redirect to Login
```

### Exit Points
- Successful login → Dashboard
- Navigate to Registration
- Navigate to Guest Flow

---

## 4. Dashboard Flow

**Goal:** Provide an at-a-glance overview of the user's wardrobe and quick access to primary actions.

**Preconditions:** User is authenticated.

### Flow Steps

```
1. [Dashboard Screen]
   - Top bar: "Dashboard" title + "Add Item" button
   - Stat cards row:
     • Total Items (count)
     • Total Outfits (count)
     • Favorites (count)
   - "Recently Added" section: last 5 clothing items (horizontal scroll)
   - "Recent Outfits" section: last 5 outfits (horizontal scroll)
   - Quick actions:
     • "Add Clothing Item" → Closet Add Flow
     • "Build Outfit" → Outfit Builder Flow
     • "Chat with Adèle" → Adèle Flow

2. User interacts with dashboard:
   ├── Clicks stat card → Navigate to relevant section (Closet, Outfits, Favorites)
   ├── Clicks recent item → [Clothing Item Detail]
   ├── Clicks recent outfit → [Outfit Detail]
   ├── Clicks "Add Item" → [Add Clothing Item Screen]
   ├── Clicks "Build Outfit" → [Outfit Builder Screen]
   └── Clicks "Chat with Adèle" → [Adèle Chat Screen]

3. (System) Dashboard data loaded on screen entry:
   → GET /api/v1/dashboard
   → Presenter updates view with stats and recent items
```

### Empty State (First-Time User)
- Stat cards show 0
- Recent sections show empty state illustrations
- Prominent CTA: "Add your first clothing item to get started"

### Exit Points
- Navigate to any primary section via sidebar or quick actions

---

## 5. Closet Flow

**Goal:** Browse, search, add, edit, and delete clothing items in the user's digital wardrobe.

**Preconditions:** User is authenticated.

### 5a. Browse Closet

```
1. [Closet Screen]
   - Top bar: "My Closet" title + "Add Item" button
   - Search bar (top)
   - Filter tabs: All | Tops | Bottoms | Dresses | Outerwear | Shoes | Accessories | Activewear
   - Additional filters: Color dropdown, Season dropdown, Favorites toggle
   - Item grid: Clothing Item Cards (responsive grid)
   - (System) GET /api/v1/clothing-items (with active filters)

2. User interactions:
   ├── Types in search → Debounced GET with search param
   ├── Clicks filter tab → GET with category filter
   ├── Clicks item card → [Clothing Item Detail]
   ├── Clicks "Add Item" → [Add Clothing Item Screen]
   └── Clicks favorite icon on card → POST toggle favorite
```

### 5b. Add Clothing Item

```
1. [Add Clothing Item Screen]
   - Top bar: "Add Item" title + "Save" button
   - Photo upload area (drag-and-drop or click to browse)
   - Form fields:
     • Name (required)
     • Category (required, dropdown)
     • Color (optional, text or color picker)
     • Season (optional, dropdown: spring/summer/autumn/winter/all)
     • Brand (optional)
     • Tags (optional, comma-separated)
     • Notes (optional, textarea)

2. User fills form and clicks "Save"
   → (System) Client validation (name + category required)
   → POST /api/v1/clothing-items

3. {Decision} Server response?
   ├── 201 Created →
   │   ├── If photo selected → POST /api/v1/clothing-items/{id}/photo
   │   └── Navigate to [Clothing Item Detail] with success toast
   ├── 422 → ⚠ Show validation errors
   └── Network error → ⚠ Show retry option, preserve form data

4. User clicks "Cancel" → Return to Closet without saving
```

### 5c. View / Edit Clothing Item

```
1. [Clothing Item Detail Screen]
   - Breadcrumb: Closet / {Category} / {Item Name}
   - Large photo display
   - Item metadata (name, category, color, season, brand, tags, notes)
   - Actions: Edit, Delete, Toggle Favorite
   - "Used in Outfits" section: list of outfits containing this item

2. User clicks "Edit"
   → [Edit Clothing Item Screen] (same as Add, pre-filled)
   → PUT /api/v1/clothing-items/{id}
   → Return to detail with success toast

3. User clicks "Delete"
   → Confirmation dialog: "Delete this item? It will be removed from all outfits."
   → {Decision} Confirm?
       ├── Yes → DELETE /api/v1/clothing-items/{id} → Navigate to Closet
       └── No → Dismiss dialog
```

---

## 6. Outfit Builder Flow

**Goal:** Compose, save, and manage outfit combinations from closet items.

**Preconditions:** User is authenticated; has at least one clothing item in closet.

### 6a. Browse Outfits

```
1. [Outfits Screen]
   - Top bar: "My Outfits" title + "Build Outfit" button
   - Filter: All | Favorites | By Occasion
   - Outfit grid: Outfit Cards
   - (System) GET /api/v1/outfits

2. User interactions:
   ├── Clicks outfit card → [Outfit Detail]
   ├── Clicks "Build Outfit" → [Outfit Builder Screen]
   └── Clicks favorite icon → POST toggle favorite
```

### 6b. Build Outfit

```
1. [Outfit Builder Screen]
   - Top bar: "Build Outfit" title + "Save" button
   - Left panel: Closet item picker (filterable by category)
   - Right panel: Outfit canvas (selected items displayed)
   - Form fields:
     • Name (required)
     • Occasion (optional, dropdown)
     • Notes (optional)

2. User selects items from left panel
   → Items appear in outfit canvas (right panel)
   → User can reorder or remove items from canvas

3. User clicks "Save"
   → (System) Validation: name required, at least 1 item selected
   → POST /api/v1/outfits with clothing_item_ids

4. {Decision} Server response?
   ├── 201 Created → Navigate to [Outfit Detail] with success toast
   ├── 422 → ⚠ Show validation errors
   └── Network error → ⚠ Show retry option

5. User clicks "Cancel" → Confirmation if items selected → Return to Outfits
```

### 6c. View / Edit Outfit

```
1. [Outfit Detail Screen]
   - Breadcrumb: Outfits / {Outfit Name}
   - Outfit canvas: all items displayed with photos
   - Metadata: name, occasion, notes
   - Actions: Edit, Delete, Toggle Favorite

2. User clicks "Edit" → [Edit Outfit Screen] (same as Builder, pre-filled)
   → PUT /api/v1/outfits/{id}

3. User clicks "Delete"
   → Confirmation dialog: "Delete this outfit?"
   → DELETE /api/v1/outfits/{id} → Navigate to Outfits
```

### Empty State
- No outfits: "Build your first outfit" illustration + CTA
- No items in closet: "Add clothing items to your closet first" + link to Closet

---

## 7. Adèle Flow

**Goal:** Enable conversational AI style guidance through a chat interface with Adèle.

**Preconditions:** User is authenticated.

### 7a. Start New Conversation

```
1. [Adèle Chat Screen]
   - Top bar: "Adèle" title with sparkle icon + "New Conversation" button
   - Left panel (optional): Conversation history list
   - Main area: Chat interface
   - Adèle welcome message displayed on first visit:
     "Hello! I'm Adèle, your personal style assistant. Ask me anything
      about your wardrobe, outfit ideas, or style advice."

2. User types message in input field and presses Enter or clicks Send
   → (System) If no active conversation → POST /api/v1/conversations (create)
   → POST /api/v1/conversations/{id}/messages

3. (System) While waiting for AI response:
   - Input disabled
   - Adèle typing indicator (three-dot pulse animation)

4. {Decision} Server response?
   ├── 200 OK → Display Adèle's response in chat bubble
   │   → Re-enable input
   │   → Auto-scroll to latest message
   ├── AI unavailable → ⚠ "Adèle is temporarily unavailable. Please try again."
   └── Network error → ⚠ Show retry button for the message
```

### 7b. Continue Existing Conversation

```
1. User clicks conversation in history panel
   → GET /api/v1/conversations/{id}
   → Load all messages into chat interface

2. User sends new message → Same as 7a step 2–4
```

### 7c. Conversation Management

```
- "New Conversation" → Clear chat, create new thread
- Delete conversation → Confirmation → DELETE /api/v1/conversations/{id}
```

### Chat UI Details

| Element | Style |
|---------|-------|
| User message bubble | Rose Light background, right-aligned |
| Adèle message bubble | Light Gray background, left-aligned, sparkle avatar |
| Timestamp | Caption size, Warm Gray, below each message |
| Input field | Full-width, bottom-fixed, Send button (Gold) |
| Message max width | 70% of chat area |

---

## 8. Profile Flow

**Goal:** View and edit user profile information and style preferences.

**Preconditions:** User is authenticated.

### Flow Steps

```
1. [Profile Screen]
   - Top bar: "Profile" title + "Edit" button
   - Avatar display (large, centered)
   - Profile information (read-only):
     • Display Name
     • Email
     • Member Since (created_at)
   - Style Preferences section:
     • Preferred Colors (tag list)
     • Preferred Styles (tag list)
     • Preferred Occasions (tag list)

2. User clicks "Edit"
   → [Edit Profile Screen]
   - Editable fields: Display Name, Avatar upload
   - Style preference tag editors (add/remove tags)
   - "Save" and "Cancel" buttons

3. User clicks "Save"
   → PUT /api/v1/users/me
   → {Decision} Success?
       ├── Yes → Return to Profile with success toast
       └── No → ⚠ Show validation errors

4. User clicks "Change Password" (link on profile)
   → [Change Password Dialog]
   - Current Password, New Password, Confirm New Password
   → PUT /api/v1/users/me/password
   → Success toast or error message
```

---

## 9. Settings Flow

**Goal:** Configure application preferences and manage account.

**Preconditions:** User is authenticated.

### Flow Steps

```
1. [Settings Screen]
   - Top bar: "Settings" title
   - Tab navigation: General | Account | About

2. [General Tab]
   - Style Preferences (link to Profile edit)
   - Default closet view: Grid / List (future)
   - No settings to configure in MVP beyond profile

3. [Account Tab]
   - Email display (read-only)
   - "Change Password" button → Change Password Dialog
   - "Delete Account" button (destructive, red)
     → Confirmation dialog:
       "This will permanently delete your account and all wardrobe data.
        Type DELETE to confirm."
     → Password verification required
     → DELETE /api/v1/users/me
     → Logout → [Guest Landing Screen]

4. [About Tab]
   - Assorti logo and version number
   - Slogan: "Style. Organize. Inspire."
   - Links: Documentation, Support (future)

5. User clicks "Log Out" (sidebar bottom)
   → Confirmation dialog: "Log out of Assorti?"
   → POST /api/v1/auth/logout
   → Clear stored tokens
   → [Guest Landing Screen]
```

---

## Flow Interaction Map

```
Guest Landing ──→ Registration ──→ Dashboard ──┬── Closet ──→ Item Detail
                │                               ├── Outfits ──→ Outfit Builder
                └── Login ──────────────────────├── Adèle Chat
                                                ├── Favorites
                                                ├── Profile
                                                └── Settings ──→ Logout
```

---

## Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2026-07-25 | Assorti Team | Initial user flows document |
