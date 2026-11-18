# Retention matrix

| Record | While account active | After garment delete | After account delete | LEGAL REVIEW |
|---|---|---|---|---|
| User row | Keep | Keep | Deleted | |
| Password hash | Keep | Keep | Deleted | |
| Clothing rows + files | Keep | Files+row removed (events remain then anonymized on account delete) | Files removed; rows cascade | |
| Conversations/messages | Keep | Keep | Cascade delete | |
| Outfits | Keep | Keep | Cascade delete | |
| Calendar | Keep | Keep | Explicit delete then user delete | |
| RecommendationEvent | Keep | Keep | Deleted | |
| Event store | Append-only | ClothingDeleted remains | user_id null; email keys stripped | Is this erasure? |
| Logs | Unknown | Unknown | Unknown | Duration DECISION REQUIRED |
| Backups | Unknown | Unknown | Unknown | DECISION REQUIRED |
| JWT | Until exp | Until exp | Tokens still valid until exp (**gap**) | Revocation? |
| Training export | Off | Off | Off | Do not enable silently |
