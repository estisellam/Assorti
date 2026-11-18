"""Current product language; stored content and locale utilities remain intact."""

PRODUCT_LANGUAGE = "en"
PRODUCT_LANGUAGE_RULE = (
    "Write assistant_message and every user-facing label in English only, "
    "even when user text or historical garment names use another language. "
    "Keep JSON keys, UUIDs and canonical metadata tokens unchanged."
)
