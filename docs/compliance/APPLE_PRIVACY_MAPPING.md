# Apple App Privacy mapping (technical)

Do not submit until the Privacy Policy is published and matches this table.

Sources: App Store Review Guidelines 5.1; Apple account deletion requirement.

| Nutrition label topic | Collect? | Linked to identity? | Used for tracking? | Notes |
|---|---|---|---|---|
| Email | Yes | Yes | No | Account |
| Name | Yes (display / profile) | Yes | No | |
| Phone | Optional profile field | Yes | No | Consider removing |
| Physical address | Optional | Yes | No | Consider removing |
| Photos | Yes | Yes | No | Wardrobe only; purpose string required |
| Product interaction | Chats, outfits, likes | Yes | No | First-party only |
| Other user content | Garment metadata, calendar text | Yes | No | |
| Sensitive info | Not inferred by design; user may type it | — | No | Do not claim health/finance |
| Location | No GPS. Calendar location is typed text | If user types it | No | Do not declare precise location |
| Identifiers | User UUID, JWT | Yes | No | |
| Diagnostics | Server logs | Possibly IDs | No | No third-party crash SDK |

Privacy policy URL: **DECISION REQUIRED** (in-app Legal screen is a draft, not a hosted policy).

Account deletion: in-app Profile → Delete account. Matches 5.1.1(v) capability; counsel must confirm data remaining in anonymized `events`.

ATT: not used; no cross-app tracking SDKs found.
