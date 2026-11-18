"""Adèle fashion reasoning agent."""

from __future__ import annotations

import json
import logging

from pydantic import BaseModel, Field

from app.ai.fashion_knowledge.registry import FashionKnowledgeRegistry, get_fashion_knowledge_registry
from app.ai.fashion_knowledge.schemas import AppliedFashionPrinciple, KnowledgeEvaluationContext
from app.ai.fashion_reasoning.prompt import REASONING_SYSTEM_PROMPT, build_reasoning_user_prompt
from app.ai.fashion_reasoning.schemas import FashionReasoningRequest, FashionReasoningResult
from app.ai.gateway.base import LLMCompletionRequest, LLMGateway, LLMMessage

logger = logging.getLogger(__name__)


class _ReasoningModelOutput(BaseModel):
    selected_candidate_index: int = Field(ge=0)
    confidence: float = Field(ge=0.0, le=1.0)
    applied_principles: list[str] = Field(default_factory=list)
    rejected_candidate_indexes: list[int] = Field(default_factory=list)
    short_explanation: str = Field(min_length=1)


class AdeleFashionReasoningAgent:
    """Evaluate valid outfit candidates and select the strongest look."""

    def __init__(
        self,
        *,
        llm_gateway: LLMGateway | None = None,
        knowledge_registry: FashionKnowledgeRegistry | None = None,
    ) -> None:
        self._llm_gateway = llm_gateway
        self._knowledge_registry = knowledge_registry or get_fashion_knowledge_registry()

    def select_best(self, request: FashionReasoningRequest) -> FashionReasoningResult:
        """Select the strongest outfit candidate using fashion reasoning."""
        if len(request.candidates) == 1:
            report_score = self._report_score(request, request.candidates[0].candidate_index)
            return self._single_candidate_result(request.candidates[0], report_score)

        knowledge = self._build_knowledge(request)
        if self._llm_gateway is not None:
            try:
                return self._select_with_llm(request, knowledge)
            except Exception:
                logger.warning("fashion_reasoning_llm_failed", exc_info=True)

        return self._fallback_selection(request, knowledge)

    def _build_knowledge(self, request: FashionReasoningRequest):
        colors: list[str] = []
        materials: list[str] = []
        styles: list[str] = []
        categories: list[str] = []
        for candidate in request.candidates:
            for item in candidate.items:
                if color := item.get("color"):
                    colors.append(color)
                if material := item.get("material"):
                    materials.append(material)
                if style := item.get("style"):
                    styles.append(style)
                if category := item.get("category"):
                    categories.append(category)
        context = KnowledgeEvaluationContext(
            user_message=request.user_message,
            occasion=request.occasion,
            season=request.season,
            style=request.style,
            creativity_level=request.creativity_level,
            candidate_colors=tuple(dict.fromkeys(colors)),
            candidate_materials=tuple(dict.fromkeys(materials)),
            candidate_styles=tuple(dict.fromkeys(styles)),
            candidate_categories=tuple(dict.fromkeys(categories)),
        )
        return self._knowledge_registry.build_bundle(context)

    def _select_with_llm(
        self,
        request: FashionReasoningRequest,
        knowledge,
    ) -> FashionReasoningResult:
        assert self._llm_gateway is not None
        user_prompt = build_reasoning_user_prompt(request, knowledge)
        completion = self._llm_gateway.complete(
            LLMCompletionRequest(
                messages=(
                    LLMMessage(role="system", content=REASONING_SYSTEM_PROMPT),
                    LLMMessage(role="user", content=user_prompt),
                ),
                temperature=0.2,
                response_format="json",
                max_output_tokens=512,
            )
        )
        payload = _ReasoningModelOutput.model_validate(json.loads(completion))
        index = payload.selected_candidate_index
        if index < 0 or index >= len(request.candidates):
            raise ValueError("Selected candidate index out of range.")
        winner = request.candidates[index]
        report = self._report_for_index(request, index)
        principles = (
            report.applied_principles[:5]
            if report is not None and report.applied_principles
            else self._merge_principles(payload.applied_principles, knowledge.principles)
        )
        intelligence_score = self._report_score(request, index)
        explanation = self._sanitize_explanation(payload.short_explanation.strip())
        return FashionReasoningResult(
            winning_item_ids=tuple(winner.item_ids),
            confidence=payload.confidence,
            applied_principles=principles,
            short_explanation=explanation,
            rejected_candidate_indexes=payload.rejected_candidate_indexes,
            selected_candidate_index=index,
            intelligence_overall_score=intelligence_score,
        )

    def _fallback_selection(
        self,
        request: FashionReasoningRequest,
        knowledge,
    ) -> FashionReasoningResult:
        ranked = sorted(
            request.candidates,
            key=lambda candidate: self._combined_rank_score(request, candidate.candidate_index),
            reverse=True,
        )
        winner = ranked[0]
        rejected = [
            candidate.candidate_index
            for candidate in request.candidates
            if candidate.candidate_index != winner.candidate_index
        ]
        report = self._report_for_index(request, winner.candidate_index)
        principles = (
            report.applied_principles[:5]
            if report is not None and report.applied_principles
            else knowledge.principles[:5]
        )
        explanation = self._natural_explanation(request, winner, principles)
        intelligence_score = report.overall_score if report is not None else None
        confidence_base = winner.engine_score
        if report is not None:
            confidence_base = max(confidence_base, report.overall_score / 10.0)
        return FashionReasoningResult(
            winning_item_ids=tuple(winner.item_ids),
            confidence=min(0.95, max(0.55, confidence_base + 0.1)),
            applied_principles=principles,
            short_explanation=explanation,
            rejected_candidate_indexes=rejected,
            selected_candidate_index=winner.candidate_index,
            intelligence_overall_score=intelligence_score,
        )

    @staticmethod
    def _single_candidate_result(candidate, report_score: float | None = None) -> FashionReasoningResult:
        names = [
            str(item.get("name", "")).strip()
            for item in getattr(candidate, "items", [])
            if item.get("name")
        ]
        if len(names) >= 2:
            explanation = f"The {names[0]} anchors the look with the {names[1]}."
        elif names:
            explanation = f"Built around the {names[0]}."
        else:
            explanation = "Selected from your wardrobe."
        return FashionReasoningResult(
            winning_item_ids=tuple(candidate.item_ids),
            confidence=min(0.95, max(0.6, (report_score or candidate.engine_score * 10) / 10.0)),
            applied_principles=[],
            short_explanation=explanation,
            rejected_candidate_indexes=[],
            selected_candidate_index=candidate.candidate_index,
            intelligence_overall_score=report_score,
        )

    @staticmethod
    def _report_score(request: FashionReasoningRequest, candidate_index: int) -> float | None:
        report = AdeleFashionReasoningAgent._report_for_index(request, candidate_index)
        return report.overall_score if report is not None else None

    @staticmethod
    def _report_for_index(request: FashionReasoningRequest, candidate_index: int):
        for report in request.evaluation_reports:
            if report.candidate_index == candidate_index:
                return report
        return None

    def _combined_rank_score(self, request: FashionReasoningRequest, candidate_index: int) -> float:
        candidate = next(
            (entry for entry in request.candidates if entry.candidate_index == candidate_index),
            request.candidates[0],
        )
        report = self._report_for_index(request, candidate_index)
        intelligence = (report.overall_score / 10.0) if report is not None else candidate.engine_score
        diversity = self._diversity_adjustment(request, candidate_index)
        color_weight = 0.18 if request.color_emphasis >= 0.6 else 0.08
        color_bonus = 0.0
        if request.color_strategy and report is not None:
            for principle in report.applied_principles:
                label = principle.principle.lower()
                if "color" in label or "palette" in label or "contrast" in label:
                    color_bonus = 0.12
                    break
        required_bonus = 0.0
        if request.required_item_ids:
            candidate = next(
                (entry for entry in request.candidates if entry.candidate_index == candidate_index),
                request.candidates[0],
            )
            if set(request.required_item_ids).issubset(set(candidate.item_ids)):
                required_bonus = 0.18
        explore_bonus = 0.06 if request.surprise_mode else 0.0
        return (
            intelligence * 0.58
            + candidate.engine_score * 0.28
            + diversity
            + color_bonus * color_weight
            + required_bonus
            + explore_bonus
        )

    @staticmethod
    def _diversity_adjustment(request: FashionReasoningRequest, candidate_index: int) -> float:
        for brief in request.diversity_briefs:
            if brief.candidate_index == candidate_index:
                return brief.diversity_bonus * 0.08 - brief.diversity_penalty * 0.01
        return 0.0

    @staticmethod
    def _natural_explanation(request, winner, principles) -> str:
        occasion = request.occasion or "the occasion"
        occasion_label = occasion.replace("_", " ")
        item_names = [str(item.get("name") or "").strip() for item in winner.items if item.get("name")]
        focal = item_names[0] if item_names else "this combination"
        if request.color_emphasis >= 0.6 and len(item_names) >= 2:
            return (
                f"The {focal.lower()} creates the focal point, while the supporting pieces "
                "keep the palette feeling intentional and fresh."
            )
        for principle in principles:
            text = principle.principle.strip()
            lowered = text.lower()
            if any(token in lowered for token in ("score", "penalty", "candidate", "intelligence")):
                continue
            if "color" in lowered or "contrast" in lowered or "balance" in lowered:
                return text if text.endswith(".") else text + "."
        return (
            f"This combination feels polished and right for {occasion_label}, "
            "with a silhouette that reads intentional rather than safe."
        )

    @staticmethod
    def _sanitize_explanation(text: str) -> str:
        blocked = (
            "fashion intelligence",
            "overall score",
            "engine score",
            "candidate score",
            "mixed style penalty",
            "confidence",
            "ranking",
            "split complementary score",
            "harmony score",
        )
        lowered = text.lower()
        if any(token in lowered for token in blocked):
            return "The contrast feels intentional and gives the look more energy."
        return text

    @staticmethod
    def _merge_principles(
        labels: list[str],
        knowledge_principles: list[AppliedFashionPrinciple],
    ) -> list[AppliedFashionPrinciple]:
        merged: list[AppliedFashionPrinciple] = []
        seen: set[str] = set()
        for label in labels:
            text = label.strip()
            if not text or text in seen:
                continue
            seen.add(text)
            merged.append(AppliedFashionPrinciple(module_id="reasoning_agent", principle=text))
        for principle in knowledge_principles:
            if principle.principle in seen:
                continue
            seen.add(principle.principle)
            merged.append(principle)
        return merged[:8]
