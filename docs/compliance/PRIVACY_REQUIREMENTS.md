# Privacy requirements (from actual behavior)

DRAFT — REQUIRES LEGAL REVIEW BEFORE PUBLICATION.

Must disclose: account identifiers; wardrobe photos and derived metadata; Adèle chats; preferences and inferred ranking signals; calendar text the user enters; local AI processing (Ollama) when enabled; storage on the operator’s server; deletion of garments and of the whole account; that photos are processed to describe garments, not to identify people; that production photos are **not** used for model training unless that setting and notice change; that JWT sessions expire; that logout does not revoke tokens server-side.

Must **not** claim: human stylist review; sale of data; third-party ads/analytics (none in current mobile/backend dependencies); GDPR “adequacy” conclusions.

Placeholders: legal entity, address, contact email, DPO, governing law, hosted policy URL, log/backup retention periods.

User rights (technical): view/edit profile and wardrobe; delete items; delete conversations; delete account (`DELETE /auth/me`). Structured export: **not implemented** (document as GDPR readiness gap).
