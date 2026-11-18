# Security checklist (technical gaps)

- [x] Passwords bcrypt
- [x] JWT required on API resources
- [x] Clothing/conversation/calendar/outfit lookups scoped by user
- [x] Category assignment uses accessible categories only
- [x] Upload magic-byte validation (clothing)
- [x] Path traversal guard on image resolve
- [x] Owner-auth file serving unless `ALLOW_PUBLIC_UPLOADS`
- [ ] TLS in production **DECISION REQUIRED**
- [ ] `SECRET_KEY` not default **P0 for production**
- [ ] JWT revocation / password-change invalidation
- [ ] Rate limits on login, upload, Vision, chat **P1**
- [ ] Avatar upload magic-byte (currently metadata allowlist only) **P1**
- [ ] Operator/least-privilege & backup encryption **DECISION REQUIRED**
- [ ] Unauthenticated attacker cannot call AI (auth required on conversations) — still no per-user quota
