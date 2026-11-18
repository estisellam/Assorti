# Google Play Data Safety mapping (technical)

Do not submit until Privacy Policy and a **web account-deletion URL** exist.

Play User Data policy: in-app deletion **and** an external web resource for account deletion. The web URL is **LEGAL-P0 / store blocker**.

| Data type | Collected | Shared | Required | Purpose (code) |
|---|---|---|---|---|
| Email | Yes | No | Yes for account | Account |
| Name | Yes | No | Yes | Account |
| Photos | Yes | No (local Ollama on same operator setup) | Yes for wardrobe | App functionality |
| User-generated content | Chats, metadata | No | Yes | App functionality |
| Personal info optional | Phone/address/gender/birth date | No | No | Profile — consider optional/removal |
| App interactions | Feedback events | No | No | Personalization (on-device/server ranking) |

Encrypted in transit: HTTPS **DECISION REQUIRED** for production (local HTTP in development).

Encrypted at rest: **DECISION REQUIRED** (depends on host disk/DB).

Deletion: `DELETE /auth/me` plus in-app UI. Web form/URL: **missing**.
