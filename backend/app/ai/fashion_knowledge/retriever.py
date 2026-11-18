"""Targeted retrieval of relevant fashion knowledge."""

from __future__ import annotations

import logging
from functools import lru_cache

from app.ai.fashion_knowledge.loader import ProfessionalKnowledgeLoader, get_professional_knowledge_loader
from app.ai.fashion_knowledge.schemas import (
    AppliedFashionPrinciple,
    FashionKnowledgeBundle,
    KnowledgeEvaluationContext,
    KnowledgeModuleSummary,
    RetrievedKnowledgeSlice,
)
from app.ai.fashion_knowledge.slicer import slice_module_for_context
from app.ai.fashion_knowledge.style_ontology import get_style_ontology_registry
from app.ai.fashion_knowledge.trend_service import get_trend_retrieval_service
from app.ai.recommendation.calendar_styling import parse_styling_target_date

logger = logging.getLogger(__name__)


_OCCASION_MODULE_MAP: dict[str, tuple[str, ...]] = {
    "wedding": ("dress_code", "color_theory", "style_theory", "fabric_texture"),
    "formal": ("dress_code", "color_theory", "style_theory", "fabric_texture"),
    "cocktail": ("dress_code", "color_theory", "style_theory", "fabric_texture"),
    "office": ("dress_code", "color_theory", "style_theory", "fabric_texture"),
    "work": ("dress_code", "color_theory", "style_theory", "fabric_texture"),
    "business": ("dress_code", "color_theory", "style_theory", "fabric_texture"),
    "vacation": ("dress_code", "color_theory", "style_theory", "fabric_texture"),
    "dinner": ("dress_code", "color_theory", "style_theory", "fabric_texture"),
    "casual": ("color_theory", "style_theory", "fabric_texture"),
    "everyday": ("color_theory", "style_theory", "fabric_texture"),
}

_DEFAULT_MODULES: tuple[str, ...] = ("color_theory", "style_theory", "fabric_texture", "dress_code")


class FashionKnowledgeRetriever:
    """Retrieve only the knowledge modules relevant to a styling request."""

    def __init__(self, loader: ProfessionalKnowledgeLoader | None = None) -> None:
        self._loader = loader or get_professional_knowledge_loader()

    def retrieve(self, context: KnowledgeEvaluationContext) -> FashionKnowledgeBundle:
        if context.styling_target_date is None and context.user_message:
            target_date = parse_styling_target_date(context.user_message)
            if target_date is not None:
                context = context.model_copy(update={"styling_target_date": target_date})

        module_ids = self.resolve_module_ids(context)
        slices: list[RetrievedKnowledgeSlice] = []
        principles: list[AppliedFashionPrinciple] = []
        summaries: list[KnowledgeModuleSummary] = []

        for module_id in module_ids:
            module = self._loader.get(module_id)
            if module is None or not module.enabled:
                continue
            if module.future_capability:
                continue
            knowledge_slice = slice_module_for_context(module, context)
            if self._slice_is_empty(knowledge_slice):
                continue
            slices.append(knowledge_slice)
            summaries.append(
                KnowledgeModuleSummary(
                    module_id=knowledge_slice.module_id,
                    name=knowledge_slice.name,
                    principle_names=[entry.name for entry in knowledge_slice.principles[:6]],
                    rule_names=[entry.name for entry in knowledge_slice.evaluation_rules[:4]],
                )
            )
            for entry in knowledge_slice.principles[:4]:
                principles.append(
                    AppliedFashionPrinciple(module_id=module_id, principle=entry.name)
                )
            for style_profile in knowledge_slice.styles[:2]:
                principles.append(
                    AppliedFashionPrinciple(module_id=module_id, principle=style_profile.name)
                )
            for dress_code in knowledge_slice.dress_codes[:1]:
                principles.append(
                    AppliedFashionPrinciple(
                        module_id=module_id,
                        principle=f"{dress_code.name} Dress Code",
                    )
                )
            for fabric in knowledge_slice.fabrics[:2]:
                principles.append(
                    AppliedFashionPrinciple(
                        module_id=module_id,
                        principle=f"{fabric.name} Styling",
                    )
                )

        archetype = get_style_ontology_registry().get_archetype(context.style)
        try:
            trend_reports = get_trend_retrieval_service().get_current_trends(season=context.season)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Trend intelligence unavailable; continuing without live reports. error=%s", exc)
            trend_reports = []
        if archetype is not None:
            for rule_name in get_style_ontology_registry().architectural_rules_for(context.style)[:6]:
                principles.append(
                    AppliedFashionPrinciple(module_id="style_archetype", principle=rule_name)
                )
        for report in trend_reports[:2]:
            principles.append(
                AppliedFashionPrinciple(
                    module_id="trend_intelligence",
                    principle=f"{report.season}: {report.mood}",
                )
            )

        return FashionKnowledgeBundle(
            retrieved_slices=slices,
            modules=summaries,
            principles=principles,
            style_archetype=archetype,
            trend_reports=trend_reports[:2],
        )

    def resolve_module_ids(self, context: KnowledgeEvaluationContext) -> tuple[str, ...]:
        occasion = (context.occasion or "").lower().replace("_", " ")
        selected: list[str] = []

        for key, modules in _OCCASION_MODULE_MAP.items():
            if key in occasion:
                selected.extend(modules)
                break
        else:
            selected.extend(_DEFAULT_MODULES)

        if context.style and "style_theory" not in selected:
            selected.append("style_theory")
        if context.season and "color_theory" not in selected:
            selected.append("color_theory")
        if context.styling_target_date is not None and "dress_code" not in selected:
            selected.append("dress_code")

        deduped: list[str] = []
        seen: set[str] = set()
        for module_id in selected:
            if module_id in seen:
                continue
            seen.add(module_id)
            deduped.append(module_id)
        return tuple(deduped)

    @staticmethod
    def _slice_is_empty(knowledge_slice: RetrievedKnowledgeSlice) -> bool:
        return not any(
            [
                knowledge_slice.concepts,
                knowledge_slice.principles,
                knowledge_slice.practical_rules,
                knowledge_slice.evaluation_rules,
                knowledge_slice.styles,
                knowledge_slice.fabrics,
                knowledge_slice.dress_codes,
            ]
        )


@lru_cache(maxsize=1)
def get_fashion_knowledge_retriever() -> FashionKnowledgeRetriever:
    """Return the cached fashion knowledge retriever."""
    return FashionKnowledgeRetriever()
