"""Tests for caption-oriented stylist brief serialization."""

from uuid import uuid4

from app.ai.intelligence.schemas import FashionScore, ScoreDimension, StylistBrief


def _score(value: float = 8.0) -> ScoreDimension:
    return ScoreDimension(
        score=value,
        confidence=0.9,
        reasons=["ok"],
        applied_rules=[],
        missing_data=[],
        warnings=[],
    )


def test_caption_prompt_payload_keeps_grounding_fields_only() -> None:
    item_id = uuid4()
    brief = StylistBrief(
        creativity_level=2,
        creativity_label="Balanced",
        fashion_scores=FashionScore(
            color_harmony=_score(),
            silhouette_balance=_score(),
            texture_coordination=_score(),
            style_profile_fit=_score(),
            creativity=_score(5),
        ),
        generated_outfit_item_ids=[item_id],
        selected_outfit_items=[
            {
                "id": str(item_id),
                "name": "Silk Blouse",
                "category": "Tops",
                "color": "Ivory",
            }
        ],
        requested_occasion="office",
        requested_style="elegant",
        requested_season="autumn",
        requested_colors=["black"],
        color_explanation="Ivory softens black.",
        applied_fashion_principles=["focal_point", "color_harmony"],
        fashion_reasoning_explanation="Coat as focal point.",
        fashion_reasoning_confidence=0.9,
        outfit_engine_score=0.84,
        outfit_explanation={
            "narrative_seeds": ["Ivory silk softens the black trousers"],
            "wardrobe_notes": ["Strong neutrals"],
            "goal_notes": ["Polished weekday look"],
            "decision_trace": {"candidates_evaluated": 12},
            "rejected_alternatives": [{"reason": "Lower color emphasis"}],
            "dimension_scores": {"color": 8.2},
            "quality_score": 0.84,
            "selected_garments": [
                {
                    "item_id": str(item_id),
                    "reasons": ["Fits occasion"],
                    "applied_modules": ["color"],
                }
            ],
            "applied_fashion_principles": ["focal_point"],
        },
    )

    payload = brief.to_caption_prompt_payload()

    assert payload["selected_outfit_items"][0]["name"] == "Silk Blouse"
    assert payload["outfit_explanation"]["narrative_seeds"] == [
        "Ivory silk softens the black trousers"
    ]
    assert "wardrobe_notes" in payload["outfit_explanation"]
    assert "goal_notes" in payload["outfit_explanation"]
    assert "decision_trace" not in payload["outfit_explanation"]
    assert "rejected_alternatives" not in payload["outfit_explanation"]
    assert "dimension_scores" not in payload["outfit_explanation"]
    assert "selected_garments" not in payload["outfit_explanation"]
    assert "quality_score" not in payload["outfit_explanation"]
    assert "outfit_engine_score" not in payload
    assert "fashion_reasoning_confidence" not in payload
    assert "creativity_level" not in payload
