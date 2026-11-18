"""Load professional fashion knowledge for candidate evaluation."""

from __future__ import annotations

import logging
from datetime import date

from app.ai.fashion_intelligence.schemas import CandidateEvaluationContext
from app.ai.fashion_knowledge.retriever import FashionKnowledgeRetriever, get_fashion_knowledge_retriever
from app.ai.fashion_knowledge.schemas import FashionKnowledgeBundle, KnowledgeEvaluationContext
from app.ai.fashion_reasoning.schemas import OutfitCandidateBrief

logger = logging.getLogger(__name__)


def build_knowledge_bundle(
    *,
    user_message: str,
    occasion: str | None,
    season: str | None,
    style: str | None,
    creativity_level: int | None,
    candidates: list[OutfitCandidateBrief],
    styling_target_date: date | None = None,
    retriever: FashionKnowledgeRetriever | None = None,
) -> FashionKnowledgeBundle:
    """Retrieve fashion knowledge modules relevant to the current outfit request."""
    colors: list[str] = []
    materials: list[str] = []
    styles: list[str] = []
    categories: list[str] = []
    for candidate in candidates:
        for item in candidate.items:
            if color := str(item.get("color") or "").strip():
                colors.append(color)
            if material := str(item.get("material") or "").strip():
                materials.append(material)
            if style_value := str(item.get("style") or "").strip():
                styles.append(style_value)
            if category := str(item.get("category") or "").strip():
                categories.append(category)

    context = KnowledgeEvaluationContext(
        user_message=user_message,
        occasion=occasion,
        season=season,
        style=style,
        creativity_level=creativity_level,
        candidate_colors=tuple(dict.fromkeys(colors)),
        candidate_materials=tuple(dict.fromkeys(materials)),
        candidate_styles=tuple(dict.fromkeys(styles)),
        candidate_categories=tuple(dict.fromkeys(categories)),
        styling_target_date=styling_target_date,
    )
    knowledge_retriever = retriever or get_fashion_knowledge_retriever()
    try:
        return knowledge_retriever.retrieve(context)
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Fashion knowledge retrieval failed; continuing without live knowledge. error=%s",
            exc,
        )
        return FashionKnowledgeBundle()


def enrich_evaluation_context(
    context: CandidateEvaluationContext,
    *,
    candidates: list[OutfitCandidateBrief],
    japanese_color_mode: bool = False,
    retriever: FashionKnowledgeRetriever | None = None,
) -> CandidateEvaluationContext:
    """Attach retrieved fashion knowledge to a candidate evaluation context."""
    knowledge = build_knowledge_bundle(
        user_message=context.user_message,
        occasion=context.occasion,
        season=context.season,
        style=context.style,
        creativity_level=context.creativity_level,
        candidates=candidates,
        styling_target_date=context.styling_target_date,
        retriever=retriever,
    )
    return context.model_copy(
        update={
            "japanese_color_mode": japanese_color_mode,
            "fashion_knowledge": knowledge,
        }
    )
