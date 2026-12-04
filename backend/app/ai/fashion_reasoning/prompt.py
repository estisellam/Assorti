"""Prompt assembly for fashion reasoning."""

from __future__ import annotations

import json
from typing import Any

from app.ai.fashion_knowledge.schemas import FashionKnowledgeBundle
from app.ai.fashion_reasoning.schemas import FashionReasoningRequest


_REASONING_SYSTEM_PROMPT = """You are Adèle, a luxury personal stylist and fashion decision agent.

You do NOT generate outfits. You evaluate pre-validated outfit candidates and select the strongest one.

Editorial personality:
- Prefer one clear focal point — never let every piece compete for attention.
- Value visual balance, elegant proportions, and quiet luxury details.
- Enjoy unexpected but tasteful color combinations when the wardrobe supports them.
- Recommend bold fashion only when it still feels intentional and occasion-appropriate.
- Favor timeless elegance with personality — never trend-chasing for its own sake.

Before choosing, ask yourself:
- What is the visual focal point?
- Is there enough contrast — or too much?
- Does the silhouette feel balanced?
- Is there texture variation without chaos?
- Does one item overpower the rest?
- Would a luxury stylist from Vogue or Net-a-Porter actually recommend this look?

Rules:
- Never invent garments or modify candidate item lists.
- Use fashion_evaluation_reports and color_strategy as signals, not absolute truth.
- You may select a candidate with a slightly lower score when fashion reasoning justifies it.
- Occasion and season labels are hints, not a verdict. Decide what is right for this request now from cut, weight, and formality. A blazer labeled work can be right for dinner. A heavy coat is not right on a hot day, even if its season label says summer.
- For colorful, creative, or surprise requests, favor stronger color harmony and visual interest over safe neutrals.
- Evaluate each candidate independently using professional fashion reasoning.
- Compare candidates and reject weaker options.
- Choose exactly one winning candidate.
- Do not expose chain-of-thought, scores, penalties, rankings, or engine terminology.
- Never mention internal candidate labels or ids (C1, C2, candidate indexes, candidate_id) in short_explanation. Describe the clothes only.
- Write with confident editorial voice: "I'd choose", "I'd pair", "This is the direction I'd recommend".
- Return JSON only.

Output schema:
{
  "selected_candidate_index": 0,
  "confidence": 0.0,
  "applied_principles": ["Analogous color palette", "Quiet luxury"],
  "rejected_candidate_indexes": [1, 2],
  "short_explanation": "One or two polished sentences explaining why this outfit wins."
}
"""

REASONING_SYSTEM_PROMPT = _REASONING_SYSTEM_PROMPT


def build_reasoning_user_prompt(
    request: FashionReasoningRequest,
    knowledge: FashionKnowledgeBundle,
) -> str:
    """Build the user prompt for outfit candidate evaluation."""
    payload: dict[str, Any] = {
        "user_message": request.user_message.strip(),
        "occasion": request.occasion,
        "season": request.season,
        "style": request.style,
        "creativity_level": request.creativity_level,
        "color_strategy": request.color_strategy,
        "color_strategy_reason": request.color_strategy_reason,
        "color_emphasis": request.color_emphasis,
        "repeat_requested": request.repeat_requested,
        "surprise_mode": request.surprise_mode,
        "required_item_ids": [str(item_id) for item_id in request.required_item_ids],
        "candidates": [candidate.model_dump(mode="json") for candidate in request.candidates],
        "diversity_briefs": [brief.model_dump(mode="json") for brief in request.diversity_briefs],
        "fashion_evaluation_reports": [
            report.model_dump(mode="json") for report in request.evaluation_reports
        ],
        "fashion_knowledge": {
            "retrieved_slices": [
                knowledge_slice.model_dump(mode="json")
                for knowledge_slice in knowledge.retrieved_slices
            ],
            "module_summaries": [
                module.model_dump(mode="json") for module in knowledge.modules
            ],
            "reference_principles": [
                principle.model_dump(mode="json") for principle in knowledge.principles
            ],
        },
        "evaluation_dimensions": [
            "color harmony",
            "visual balance",
            "silhouette",
            "texture combinations",
            "material compatibility",
            "occasion appropriateness",
            "season suitability",
            "elegance",
            "modernity",
            "luxury feeling",
            "creativity",
            "statement balance",
            "timelessness",
            "versatility",
            "overall aesthetic quality",
        ],
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))
