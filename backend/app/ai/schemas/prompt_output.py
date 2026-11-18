"""Expected JSON output contract for Adèle prompt responses."""

from pydantic import BaseModel, Field

from app.ai.schemas.structured_response import AdelleStructuredResponse

# Minimal contract the LLM must produce. Everything else is backend-derived.
CANONICAL_LLM_JSON_CONTRACT = """{
  "assistant_message": "Natural language answer for the user.",
  "recommended_item_ids": [],
  "recommended_outfit_ids": [],
  "missing_categories": [],
  "confidence": 0.92
}"""

# Compact contract sent to the model for outfit caption-only requests.
COMPACT_OUTFIT_JSON_CONTRACT = """{
  "assistant_message": "I'd go with this look. It's elegant, effortless and perfect for dinner.",
  "recommended_item_ids": ["uuid-1", "uuid-2", "uuid-3"],
  "recommended_outfit_ids": [],
  "missing_categories": [],
  "confidence": 0.94
}"""

COMPACT_CLARIFICATION_JSON_CONTRACT = """{
  "assistant_message": "What are we dressing for?",
  "recommended_item_ids": [],
  "recommended_outfit_ids": [],
  "missing_categories": [],
  "confidence": 1.0
}"""


class AdellePromptOutput(AdelleStructuredResponse):
    """JSON shape Adèle prompts instruct the LLM to return."""

    assistant_message: str = Field(
        min_length=1,
        description="Natural language answer shown to the user.",
    )


ADELE_JSON_OUTPUT_CONTRACT = CANONICAL_LLM_JSON_CONTRACT

# Optional LLM fields — the backend validator and enricher derive these when omitted.
OPTIONAL_LLM_RESPONSE_FIELDS = (
    "item_recommendations",
    "outfit_recommendations",
    "shopping_recommendations",
    "explanations",
    "confidence_breakdown",
    "explainability",
    "wardrobe_gaps",
    "generated_outfit",
)
