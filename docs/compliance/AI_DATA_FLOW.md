# AI data flow

```
User photo → API (auth) → magic-byte ingest → stored variants
                → Vision (qwen3-vl:2b-instruct): image + garment-only prompt
                → metadata on clothing item (no email/user id in Ollama payload)

User chat → API (auth) → wardrobe context sanitizer (strips email/tokens/phone/user_id keys)
         → Ollama llama3.2 chat (bounded history)
         → optional Fashion planner: compact candidates C1–C12 + user_text as data
         → deterministic validator is authoritative
```

Isolation: clothing/conversations loaded with `user_id`. Tests in `tests/privacy/`.

Prompt injection: user_text wrapped as data; injection phrases detected for chat; garment names still data in compact descriptors.

Not sent: passwords, JWTs, image URLs to Fashion, raw RecommendationEvent dumps, other users’ wardrobes.

Training: `eligible_for_supervised_training` is false unless `ALLOW_MODEL_TRAINING_EXPORT` (default false). Eval eligibility is separate and still does not launch training.
