"""Validation and safe repair of Adèle LLM responses."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from app.ai.intelligence.schemas import FashionScore
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.prompt_output import AdellePromptOutput
from app.ai.schemas.recommendation_constants import (
    KNOWN_MATCH_FACTORS,
    KNOWN_RECOMMENDATION_SOURCES,
    EstimatedImpact,
    RecommendationPriority,
    WardrobeBalance,
    WardrobeGapType,
)
from app.ai.schemas.structured_response import (
    AdelleStructuredResponse,
    ConfidenceBreakdown,
    GeneratedOutfitRecommendation,
    ItemRecommendationDetail,
    OutfitRecommendationDetail,
    RecommendationExplainability,
    RecommendationExplanation,
    ShoppingRecommendation,
    WardrobeGapAnalysis,
    WardrobeGapEntry,
)
from app.core.exceptions import AIResponseValidationError, InvalidAIResponseError
from app.ai.services.caption_grounding import check_caption_grounding
from app.ai.services.response_normalizer import normalize_response_payload
from app.ai.persona.message_polisher import polish_assistant_message
from app.ai.services.user_facing_text import sanitize_user_facing_text

logger = logging.getLogger(__name__)


_JSON_CODE_BLOCK_PATTERN = re.compile(
    r"```(?:json)?\s*(\{.*?\})\s*```",
    re.DOTALL | re.IGNORECASE,
)


@dataclass(frozen=True)
class ValidationContext:
    """Allowlists used to validate LLM references."""

    intent: AdelleIntent
    allowed_item_ids: frozenset[UUID]
    allowed_outfit_ids: frozenset[UUID]
    owned_shopping_signatures: frozenset[str] = frozenset()
    backend_fashion_scores: FashionScore | None = None
    locked_outfit_item_ids: tuple[UUID, ...] = ()
    locked_outfit_score: float | None = None
    locked_outfit_occasion: str | None = None
    locked_outfit_style: str | None = None
    locked_outfit_applied_principles: tuple[str, ...] = ()
    locked_outfit_confidence: float | None = None
    locked_outfit_reasoning_summary: str | None = None
    locked_outfit_items: tuple[dict[str, str], ...] = ()
    locked_outfit_taste: dict[str, list[str] | str] | None = None
    user_message: str = ""
    response_locale: str | None = None


@dataclass
class ValidationResult:
    """Outcome of validating and optionally repairing an LLM response."""

    output: AdellePromptOutput
    repaired: bool = False
    removed_item_ids: list[UUID] = field(default_factory=list)
    removed_outfit_ids: list[UUID] = field(default_factory=list)
    validation_errors: list[str] = field(default_factory=list)
    grounding_failed: bool = False
    grounding_violations: list[str] = field(default_factory=list)


class ResponseValidator:
    """Parse, validate, and safely repair Adèle structured responses."""

    def validate_and_repair(
        self,
        raw_content: str,
        context: ValidationContext,
    ) -> ValidationResult:
        """Validate without allowing Pydantic inputs into diagnostic boundaries."""
        try:
            return self._validate_and_repair(raw_content, context)
        except ValidationError as exc:
            from app.core.validation_diagnostics import model_validation_diagnostics
            diagnostics = model_validation_diagnostics(exc, AdellePromptOutput)
        # Raise outside the except block: no raw Pydantic exception chain.
        logger.error("response_validator_pydantic_failed intent=%s diagnostics=%s",
                     context.intent.value, diagnostics)
        raise InvalidAIResponseError(details=diagnostics)

    def _validate_and_repair(
        self, raw_content: str, context: ValidationContext,
    ) -> ValidationResult:
        """Parse LLM output, validate references, and repair when possible."""
        logger.info(
            "response_validator_input intent=%s length=%d",
            context.intent.value,
            len(raw_content),
        )
        payload = self._parse_json_payload(raw_content, intent=context.intent)
        original_message = payload.get("assistant_message") if isinstance(payload, dict) else None
        if isinstance(original_message, str) and not original_message.strip():
            raise AIResponseValidationError(details={"reason": "empty_assistant_message"})
        payload, normalization_repairs = normalize_response_payload(payload)
        payload = self._preprocess_payload(payload)
        if normalization_repairs:
            logger.info(
                "response_validator_normalized intent=%s repairs=%s",
                context.intent.value,
                normalization_repairs[:12],
            )

        logger.info(
            "response_validator_preprocessed intent=%s field_count=%d",
            context.intent.value,
            len(payload),
        )
        parsed = AdellePromptOutput.model_validate(payload)

        repaired = bool(normalization_repairs)
        removed_items: list[UUID] = []
        removed_outfits: list[UUID] = []
        validation_errors: list[str] = list(normalization_repairs)

        item_recommendations, item_repairs, item_removed = self._sanitize_item_recommendations(
            parsed.item_recommendations,
            allowed_item_ids=context.allowed_item_ids,
        )
        if item_repairs:
            repaired = True
            validation_errors.extend(item_repairs)
        removed_items.extend(item_removed)

        outfit_recommendations, outfit_repairs, outfit_removed = self._sanitize_outfit_recommendations(
            parsed.outfit_recommendations,
            allowed_outfit_ids=context.allowed_outfit_ids,
        )
        if outfit_repairs:
            repaired = True
            validation_errors.extend(outfit_repairs)
        removed_outfits.extend(outfit_removed)

        item_ids_from_rich = [entry.item_id for entry in item_recommendations]
        outfit_ids_from_rich = [entry.outfit_id for entry in outfit_recommendations]

        item_ids, removed_item_ids = self._filter_known_ids(
            parsed.recommended_item_ids or item_ids_from_rich,
            context.allowed_item_ids,
        )
        if removed_item_ids:
            repaired = True
            removed_items.extend(removed_item_ids)
            validation_errors.append("Removed unknown recommended_item_ids.")

        outfit_ids, removed_outfit_ids = self._filter_known_ids(
            parsed.recommended_outfit_ids or outfit_ids_from_rich,
            context.allowed_outfit_ids,
        )
        if removed_outfit_ids:
            repaired = True
            removed_outfits.extend(removed_outfit_ids)
            validation_errors.append("Removed unknown recommended_outfit_ids.")

        item_ids = self._dedupe_preserve_order(item_ids)
        outfit_ids = self._dedupe_preserve_order(outfit_ids)
        item_recommendations = [
            entry for entry in item_recommendations if entry.item_id in set(item_ids)
        ]
        outfit_recommendations = [
            entry for entry in outfit_recommendations if entry.outfit_id in set(outfit_ids)
        ]

        if not item_recommendations and item_ids:
            item_recommendations, built_repairs = self._build_item_recommendations_from_ids(
                item_ids,
                parsed,
            )
            if built_repairs:
                repaired = True
                validation_errors.extend(built_repairs)

        if not outfit_recommendations and outfit_ids:
            outfit_recommendations, built_repairs = self._build_outfit_recommendations_from_ids(
                outfit_ids,
                parsed,
            )
            if built_repairs:
                repaired = True
                validation_errors.extend(built_repairs)

        generated_outfit: GeneratedOutfitRecommendation | None = None
        if context.locked_outfit_item_ids:
            locked_ids = list(context.locked_outfit_item_ids)
            item_ids = locked_ids
            item_recommendations = [
                entry for entry in item_recommendations if entry.item_id in set(locked_ids)
            ]
            if not item_recommendations:
                item_recommendations, built_repairs = self._build_item_recommendations_from_ids(
                    locked_ids,
                    parsed,
                )
                if built_repairs:
                    repaired = True
                    validation_errors.extend(built_repairs)
            outfit_ids = []
            outfit_recommendations = []
            generated_outfit = GeneratedOutfitRecommendation(
                item_ids=locked_ids,
                overall_score=min(1.0, context.locked_outfit_score or 0.75),
                style_label=context.locked_outfit_style,
                occasion=context.locked_outfit_occasion,
                applied_principles=list(context.locked_outfit_applied_principles),
                confidence=context.locked_outfit_confidence,
                reasoning_summary=sanitize_user_facing_text(context.locked_outfit_reasoning_summary) or None,
                generated_from=["outfit_engine", "fashion_reasoning_agent"],
            )
            repaired = True
            validation_errors.append("Locked outfit item IDs from backend outfit engine.")

        explanations, explanations_repaired, explanation_errors = self._sanitize_explanations(
            parsed.explanations,
            allowed_item_ids=context.allowed_item_ids,
            allowed_outfit_ids=context.allowed_outfit_ids,
        )
        if explanations_repaired:
            repaired = True
            validation_errors.extend(explanation_errors)

        shopping_recommendations, shopping_repaired, shopping_errors = self._sanitize_shopping(
            parsed.shopping_recommendations,
            owned_signatures=context.owned_shopping_signatures,
        )
        if shopping_repaired:
            repaired = True
            validation_errors.extend(shopping_errors)

        explanations, added_explanations = self._ensure_recommendation_explanations(
            item_ids=item_ids,
            outfit_ids=outfit_ids,
            item_recommendations=item_recommendations,
            outfit_recommendations=outfit_recommendations,
            shopping_recommendations=shopping_recommendations,
            existing_explanations=explanations,
            intent=context.intent,
        )
        if added_explanations:
            repaired = True
            validation_errors.append("Added missing recommendation explanations.")

        confidence = self._normalize_confidence(parsed.confidence)
        if confidence != parsed.confidence:
            repaired = True

        confidence_breakdown, breakdown_repaired = self._sanitize_confidence_breakdown(
            parsed.confidence_breakdown,
            fallback_overall=confidence,
        )
        if breakdown_repaired:
            repaired = True

        explainability, explainability_repaired = self._sanitize_explainability(parsed.explainability)
        if explainability_repaired:
            repaired = True

        wardrobe_gaps, gaps_repaired = self._sanitize_wardrobe_gaps(parsed.wardrobe_gaps)
        if gaps_repaired:
            repaired = True

        fashion_scores = context.backend_fashion_scores
        if fashion_scores is not None and parsed.fashion_scores != fashion_scores:
            repaired = True
            validation_errors.append("Replaced LLM-provided fashion_scores with backend scores.")

        assistant_message = sanitize_user_facing_text(parsed.assistant_message.strip())
        assistant_message, polish_repairs = polish_assistant_message(assistant_message)
        if polish_repairs:
            repaired = True
            validation_errors.extend(polish_repairs)
        if not assistant_message:
            raise AIResponseValidationError(
                details={"reason": "assistant_message is empty after validation."},
            )

        if context.intent == AdelleIntent.STYLE_QUESTION:
            from app.ai.services.hebrew_style_answer import (
                english_style_fallback,
                hebrew_style_fallback,
                style_answer_needs_fallback,
            )

            if style_answer_needs_fallback(assistant_message, user_message=context.user_message, expected_locale=context.response_locale):
                if context.response_locale == "he" or (context.response_locale is None and any("\u0590" <= char <= "\u05ff" for char in (context.user_message or ""))):
                    assistant_message = hebrew_style_fallback(context.user_message or assistant_message)
                else:
                    assistant_message = english_style_fallback(context.user_message or assistant_message)
                repaired = True
                validation_errors.append("Replaced unusable style answer with grounded fallback.")
                logger.info("adelle_style_model_failed_language=true")

        grounding_failed = False
        grounding_violations: list[str] = []
        if context.locked_outfit_item_ids and context.locked_outfit_items:
            grounding_result = check_caption_grounding(
                assistant_message,
                context.locked_outfit_items,
            )
            if not grounding_result.is_grounded:
                grounding_failed = True
                grounding_violations = list(grounding_result.violations)
                repaired = True
                validation_errors.extend(
                    [
                        f"Ungrounded caption mention: {violation}"
                        for violation in grounding_result.violations
                    ]
                )

        structured = AdelleStructuredResponse(
            recommended_item_ids=item_ids,
            recommended_outfit_ids=outfit_ids,
            missing_categories=list(parsed.missing_categories),
            shopping_recommendations=shopping_recommendations,
            explanations=explanations,
            confidence=confidence,
            item_recommendations=item_recommendations,
            outfit_recommendations=outfit_recommendations,
            generated_outfit=generated_outfit,
            confidence_breakdown=confidence_breakdown,
            explainability=explainability,
            wardrobe_gaps=wardrobe_gaps,
            fashion_scores=fashion_scores,
        )

        output = AdellePromptOutput(
            assistant_message=assistant_message,
            **structured.model_dump(),
        )

        if self._requires_recommendations(context.intent) and not self._has_actionable_output(output):
            logger.error(
                "response_validator_missing_required_content intent=%s",
                context.intent.value,
            )
            raise AIResponseValidationError(
                details={
                    "reason": "Response lacks required recommendation content for intent.",
                    "intent": context.intent.value,
                },
            )

        return ValidationResult(
            output=output,
            repaired=repaired,
            removed_item_ids=removed_items,
            removed_outfit_ids=removed_outfits,
            validation_errors=validation_errors,
            grounding_failed=grounding_failed,
            grounding_violations=grounding_violations,
        )

    @staticmethod
    def _preprocess_payload(payload: dict[str, Any]) -> dict[str, Any]:
        """Normalize known repairable fields before strict schema validation."""
        normalized = dict(payload)
        normalized = ResponseValidator._strip_invalid_uuid_references(normalized)
        normalized = ResponseValidator._coerce_wardrobe_gaps_payload(normalized)

        for key in ("confidence",):
            value = normalized.get(key)
            if isinstance(value, (int, float)):
                normalized[key] = max(0.0, min(1.0, float(value)))

        breakdown = normalized.get("confidence_breakdown")
        if isinstance(breakdown, dict):
            for score_key in (
                "overall_confidence",
                "style_confidence",
                "color_confidence",
                "occasion_confidence",
            ):
                score = breakdown.get(score_key)
                if isinstance(score, (int, float)):
                    breakdown[score_key] = max(0.0, min(1.0, float(score)))

        for collection_key in ("item_recommendations", "outfit_recommendations"):
            entries = normalized.get(collection_key)
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                for score_key in (
                    "recommendation_score",
                    "confidence",
                    "overall_score",
                    "style_score",
                    "color_score",
                    "season_score",
                    "occasion_score",
                ):
                    score = entry.get(score_key)
                    if isinstance(score, (int, float)):
                        entry[score_key] = max(0.0, min(1.0, float(score)))
                priority = entry.get("recommendation_priority")
                if priority is not None and priority not in {
                    member.value for member in RecommendationPriority
                }:
                    entry["recommendation_priority"] = RecommendationPriority.MEDIUM.value

        shopping_entries = normalized.get("shopping_recommendations")
        if isinstance(shopping_entries, list):
            for entry in shopping_entries:
                if not isinstance(entry, dict):
                    continue
                priority = entry.get("priority")
                if priority is not None and priority not in {
                    member.value for member in RecommendationPriority
                }:
                    entry["priority"] = RecommendationPriority.MEDIUM.value
                impact = entry.get("estimated_impact")
                if impact is not None and impact not in {member.value for member in EstimatedImpact}:
                    entry["estimated_impact"] = EstimatedImpact.MEDIUM.value

        return normalized

    @staticmethod
    def _coerce_wardrobe_gaps_payload(payload: dict[str, Any]) -> dict[str, Any]:
        """Repair common LLM wardrobe_gaps shapes before strict validation."""
        gaps = payload.get("wardrobe_gaps")
        if not isinstance(gaps, dict):
            return payload

        normalized_gaps = dict(gaps)
        normalized_gaps["color_imbalances"] = ResponseValidator._coerce_gap_entries(
            normalized_gaps.get("color_imbalances"),
            gap_type=WardrobeGapType.COLOR_IMBALANCE,
            value_field="color",
        )
        normalized_gaps["missing_seasonal_items"] = ResponseValidator._coerce_gap_entries(
            normalized_gaps.get("missing_seasonal_items"),
            gap_type=WardrobeGapType.MISSING_SEASONAL,
            value_field="season",
        )
        normalized_gaps["gaps"] = ResponseValidator._coerce_gap_entries(
            normalized_gaps.get("gaps"),
            gap_type=WardrobeGapType.WARDROBE_BALANCE,
        )

        balance = normalized_gaps.get("wardrobe_balance")
        if balance is not None and balance not in WardrobeBalance:
            normalized_gaps["wardrobe_balance"] = WardrobeBalance.SKEWED.value

        payload["wardrobe_gaps"] = normalized_gaps
        return payload

    @staticmethod
    def _coerce_gap_entries(
        entries: Any,
        *,
        gap_type: WardrobeGapType,
        value_field: str | None = None,
    ) -> list[dict[str, Any]]:
        """Convert string or partial gap entries into WardrobeGapEntry-shaped dicts."""
        if not isinstance(entries, list):
            return []

        coerced: list[dict[str, Any]] = []
        for entry in entries:
            if isinstance(entry, str):
                normalized = entry.strip()
                if not normalized:
                    continue
                payload: dict[str, Any] = {
                    "gap_type": gap_type.value,
                    "description": f"Identified gap: {normalized}.",
                    "severity": RecommendationPriority.MEDIUM.value,
                }
                if value_field is not None:
                    payload[value_field] = normalized
                coerced.append(payload)
                continue
            if isinstance(entry, dict):
                coerced_entry = dict(entry)
                if not coerced_entry.get("gap_type"):
                    coerced_entry["gap_type"] = gap_type.value
                if not str(coerced_entry.get("description", "")).strip():
                    label = coerced_entry.get(value_field or "category") or gap_type.value
                    coerced_entry["description"] = f"Identified gap: {label}."
                coerced.append(coerced_entry)
        return coerced

    @staticmethod
    def _parse_uuid(value: Any) -> UUID | None:
        """Return a UUID when the value is valid, otherwise None."""
        if value is None:
            return None
        try:
            return UUID(str(value))
        except (ValueError, TypeError, AttributeError):
            return None

    @staticmethod
    def _filter_uuid_strings(values: Any) -> list[str]:
        """Keep only list entries that parse as UUIDs."""
        if not isinstance(values, list):
            return []
        kept: list[str] = []
        for value in values:
            parsed = ResponseValidator._parse_uuid(value)
            if parsed is not None:
                kept.append(str(parsed))
        return kept

    @classmethod
    def _strip_invalid_uuid_references(cls, payload: dict[str, Any]) -> dict[str, Any]:
        """Drop hallucinated IDs before strict schema validation."""
        normalized = dict(payload)
        normalized["recommended_item_ids"] = cls._filter_uuid_strings(
            normalized.get("recommended_item_ids"),
        )
        normalized["recommended_outfit_ids"] = cls._filter_uuid_strings(
            normalized.get("recommended_outfit_ids"),
        )

        item_recommendations = normalized.get("item_recommendations")
        if isinstance(item_recommendations, list):
            normalized["item_recommendations"] = [
                entry
                for entry in item_recommendations
                if isinstance(entry, dict) and cls._parse_uuid(entry.get("item_id")) is not None
            ]

        outfit_recommendations = normalized.get("outfit_recommendations")
        if isinstance(outfit_recommendations, list):
            normalized["outfit_recommendations"] = [
                entry
                for entry in outfit_recommendations
                if isinstance(entry, dict) and cls._parse_uuid(entry.get("outfit_id")) is not None
            ]

        explanations = normalized.get("explanations")
        if isinstance(explanations, list):
            sanitized_explanations: list[dict[str, Any]] = []
            for entry in explanations:
                if not isinstance(entry, dict):
                    continue
                sanitized_entry = dict(entry)
                if cls._parse_uuid(sanitized_entry.get("item_id")) is None:
                    sanitized_entry["item_id"] = None
                if cls._parse_uuid(sanitized_entry.get("outfit_id")) is None:
                    sanitized_entry["outfit_id"] = None
                explanation = sanitized_entry.get("explanation")
                if isinstance(explanation, str):
                    sanitized_entry["explanation"] = sanitize_user_facing_text(explanation)
                sanitized_explanations.append(sanitized_entry)
            normalized["explanations"] = sanitized_explanations

        for collection_key in ("item_recommendations", "outfit_recommendations"):
            entries = normalized.get(collection_key)
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                entry["influencing_item_ids"] = cls._filter_uuid_strings(
                    entry.get("influencing_item_ids"),
                )

        explainability = normalized.get("explainability")
        if isinstance(explainability, dict):
            explainability["influencing_item_ids"] = cls._filter_uuid_strings(
                explainability.get("influencing_item_ids"),
            )

        return normalized

    def _sanitize_item_recommendations(
        self,
        recommendations: list[ItemRecommendationDetail],
        *,
        allowed_item_ids: frozenset[UUID],
    ) -> tuple[list[ItemRecommendationDetail], list[str], list[UUID]]:
        sanitized: list[ItemRecommendationDetail] = []
        repairs: list[str] = []
        removed: list[UUID] = []

        for recommendation in recommendations:
            if recommendation.item_id not in allowed_item_ids:
                removed.append(recommendation.item_id)
                repairs.append("Removed item_recommendation with unknown item_id.")
                continue

            explanation = sanitize_user_facing_text(recommendation.explanation.strip())
            if not explanation:
                explanation = "Selected because it fits the current styling request."
                repairs.append("Added fallback explanation to item_recommendation.")

            sanitized.append(
                ItemRecommendationDetail(
                    item_id=recommendation.item_id,
                    recommendation_score=self._normalize_confidence(recommendation.recommendation_score) or 0.5,
                    confidence=self._normalize_confidence(recommendation.confidence) or 0.7,
                    recommendation_priority=self._sanitize_priority(recommendation.recommendation_priority),
                    match_factors=self._sanitize_match_factors(recommendation.match_factors),
                    explanation=explanation,
                    generated_from=self._sanitize_sources(recommendation.generated_from),
                    influencing_item_ids=self._filter_known_id_list(
                        recommendation.influencing_item_ids,
                        allowed_item_ids,
                    ),
                    style_profiles_used=list(recommendation.style_profiles_used),
                    colors_considered=list(recommendation.colors_considered),
                    preferences_considered=list(recommendation.preferences_considered),
                )
            )

        return sanitized, repairs, removed

    def _sanitize_outfit_recommendations(
        self,
        recommendations: list[OutfitRecommendationDetail],
        *,
        allowed_outfit_ids: frozenset[UUID],
    ) -> tuple[list[OutfitRecommendationDetail], list[str], list[UUID]]:
        sanitized: list[OutfitRecommendationDetail] = []
        repairs: list[str] = []
        removed: list[UUID] = []

        for recommendation in recommendations:
            if recommendation.outfit_id not in allowed_outfit_ids:
                removed.append(recommendation.outfit_id)
                repairs.append("Removed outfit_recommendation with unknown outfit_id.")
                continue

            explanation = sanitize_user_facing_text(recommendation.explanation.strip())
            if not explanation:
                explanation = "Selected because this saved outfit matches the styling request."
                repairs.append("Added fallback explanation to outfit_recommendation.")

            sanitized.append(
                OutfitRecommendationDetail(
                    outfit_id=recommendation.outfit_id,
                    overall_score=self._normalize_confidence(recommendation.overall_score) or 0.5,
                    style_score=self._normalize_confidence(recommendation.style_score) or 0.5,
                    color_score=self._normalize_confidence(recommendation.color_score) or 0.5,
                    season_score=self._normalize_confidence(recommendation.season_score) or 0.5,
                    occasion_score=self._normalize_confidence(recommendation.occasion_score) or 0.5,
                    explanation=explanation,
                    generated_from=self._sanitize_sources(recommendation.generated_from),
                    style_profiles_used=list(recommendation.style_profiles_used),
                    colors_considered=list(recommendation.colors_considered),
                    preferences_considered=list(recommendation.preferences_considered),
                    influencing_item_ids=list(recommendation.influencing_item_ids),
                )
            )

        return sanitized, repairs, removed

    @staticmethod
    def _sanitize_shopping(
        recommendations: list[ShoppingRecommendation],
        *,
        owned_signatures: frozenset[str],
    ) -> tuple[list[ShoppingRecommendation], bool, list[str]]:
        sanitized: list[ShoppingRecommendation] = []
        repaired = False
        errors: list[str] = []

        for recommendation in recommendations:
            if ResponseValidator._matches_owned_shopping_item(
                recommendation.suggestion,
                recommendation.category,
                owned_signatures,
            ):
                repaired = True
                errors.append("Removed shopping recommendation for an item already in the wardrobe.")
                continue
            reasoning = recommendation.reasoning.strip()
            if not reasoning:
                reasoning = "This purchase would improve balance in the user's wardrobe."
                repaired = True
                errors.append("Added fallback reasoning to shopping recommendation.")

            priority = recommendation.priority
            if priority is None:
                priority = RecommendationPriority.MEDIUM
                repaired = True

            sanitized.append(
                ShoppingRecommendation(
                    suggestion=recommendation.suggestion.strip(),
                    reasoning=reasoning,
                    category=recommendation.category,
                    priority=priority,
                    related_styles=list(recommendation.related_styles),
                    estimated_impact=recommendation.estimated_impact,
                    generated_from=ResponseValidator._sanitize_sources(recommendation.generated_from),
                )
            )

        return sanitized, repaired, errors

    @staticmethod
    def _normalize_shopping_text(value: str | None) -> str:
        return " ".join((value or "").strip().lower().split())

    @classmethod
    def _matches_owned_shopping_item(
        cls,
        suggestion: str,
        category: str | None,
        owned_signatures: frozenset[str],
    ) -> bool:
        """Return True when a shopping suggestion matches an owned wardrobe item."""
        if not owned_signatures:
            return False
        normalized_suggestion = cls._normalize_shopping_text(suggestion)
        for signature in owned_signatures:
            normalized_signature = cls._normalize_shopping_text(signature)
            if not normalized_signature:
                continue
            if normalized_signature == normalized_suggestion:
                return True
            if normalized_signature in normalized_suggestion:
                return True
            if normalized_suggestion in normalized_signature:
                return True
        return False

    @staticmethod
    def _sanitize_confidence_breakdown(
        breakdown: ConfidenceBreakdown | None,
        *,
        fallback_overall: float | None,
    ) -> tuple[ConfidenceBreakdown | None, bool]:
        if breakdown is None:
            if fallback_overall is None:
                return None, False
            return (
                ConfidenceBreakdown(
                    overall_confidence=fallback_overall,
                    style_confidence=fallback_overall,
                    color_confidence=max(0.0, fallback_overall - 0.05),
                    occasion_confidence=max(0.0, fallback_overall - 0.05),
                ),
                True,
            )

        repaired = False
        overall = breakdown.overall_confidence
        style = breakdown.style_confidence
        color = breakdown.color_confidence
        occasion = breakdown.occasion_confidence

        normalized_overall = ResponseValidator._normalize_confidence(overall) or 0.7
        if normalized_overall != overall:
            repaired = True

        return (
            ConfidenceBreakdown(
                overall_confidence=normalized_overall,
                style_confidence=ResponseValidator._normalize_confidence(style),
                color_confidence=ResponseValidator._normalize_confidence(color),
                occasion_confidence=ResponseValidator._normalize_confidence(occasion),
            ),
            repaired,
        )

    @staticmethod
    def _sanitize_explainability(
        explainability: RecommendationExplainability | None,
    ) -> tuple[RecommendationExplainability | None, bool]:
        if explainability is None:
            return None, False
        return (
            RecommendationExplainability(
                summary=explainability.summary,
                colors_influenced=list(explainability.colors_influenced),
                style_profiles_used=list(explainability.style_profiles_used),
                influencing_item_ids=list(explainability.influencing_item_ids),
                preferences_considered=list(explainability.preferences_considered),
                generated_from=ResponseValidator._sanitize_sources(explainability.generated_from),
            ),
            False,
        )

    @staticmethod
    def _sanitize_wardrobe_gaps(
        gaps: WardrobeGapAnalysis | None,
    ) -> tuple[WardrobeGapAnalysis | None, bool]:
        if gaps is None:
            return None, False

        def sanitize_entries(entries: list[WardrobeGapEntry]) -> list[WardrobeGapEntry]:
            sanitized_entries: list[WardrobeGapEntry] = []
            for entry in entries:
                sanitized_entries.append(
                    WardrobeGapEntry(
                        gap_type=entry.gap_type,
                        description=entry.description.strip() or "Wardrobe gap detected.",
                        severity=ResponseValidator._sanitize_priority(entry.severity),
                        category=entry.category,
                        color=entry.color,
                        season=entry.season,
                    )
                )
            return sanitized_entries

        balance = gaps.wardrobe_balance
        if balance is not None and balance not in WardrobeBalance:
            balance = WardrobeBalance.SKEWED

        return (
            WardrobeGapAnalysis(
                missing_categories=list(gaps.missing_categories),
                color_imbalances=sanitize_entries(gaps.color_imbalances),
                missing_seasonal_items=sanitize_entries(gaps.missing_seasonal_items),
                wardrobe_balance=balance,
                duplicate_categories=list(gaps.duplicate_categories),
                missing_formal_wear=gaps.missing_formal_wear,
                missing_casual_wear=gaps.missing_casual_wear,
                gaps=sanitize_entries(gaps.gaps),
            ),
            False,
        )

    @staticmethod
    def _build_item_recommendations_from_ids(
        item_ids: list[UUID],
        parsed: AdellePromptOutput,
    ) -> tuple[list[ItemRecommendationDetail], list[str]]:
        explanation_by_item = {
            entry.item_id: entry
            for entry in parsed.explanations
            if entry.item_id is not None
        }
        overall = parsed.confidence or 0.7
        recommendations: list[ItemRecommendationDetail] = []
        for index, item_id in enumerate(item_ids):
            explanation_entry = explanation_by_item.get(item_id)
            recommendations.append(
                ItemRecommendationDetail(
                    item_id=item_id,
                    recommendation_score=max(0.5, overall - index * 0.03),
                    confidence=overall,
                    recommendation_priority=RecommendationPriority.MEDIUM,
                    match_factors=["llm_reasoning"],
                    explanation=(
                        explanation_entry.explanation
                        if explanation_entry
                        else "Selected because it fits the current styling request."
                    ),
                    generated_from=ResponseValidator._sanitize_sources(
                        explanation_entry.generated_from if explanation_entry else ["llm_reasoning"]
                    ),
                )
            )
        return recommendations, ["Built item_recommendations from legacy recommended_item_ids."]

    @staticmethod
    def _build_outfit_recommendations_from_ids(
        outfit_ids: list[UUID],
        parsed: AdellePromptOutput,
    ) -> tuple[list[OutfitRecommendationDetail], list[str]]:
        explanation_by_outfit = {
            entry.outfit_id: entry
            for entry in parsed.explanations
            if entry.outfit_id is not None
        }
        overall = parsed.confidence or 0.7
        recommendations: list[OutfitRecommendationDetail] = []
        for index, outfit_id in enumerate(outfit_ids):
            explanation_entry = explanation_by_outfit.get(outfit_id)
            score = max(0.5, overall - index * 0.03)
            recommendations.append(
                OutfitRecommendationDetail(
                    outfit_id=outfit_id,
                    overall_score=score,
                    style_score=score,
                    color_score=max(0.4, score - 0.05),
                    season_score=max(0.4, score - 0.05),
                    occasion_score=max(0.4, score - 0.05),
                    explanation=(
                        explanation_entry.explanation
                        if explanation_entry
                        else "Selected because this saved outfit matches the styling request."
                    ),
                    generated_from=ResponseValidator._sanitize_sources(
                        explanation_entry.generated_from if explanation_entry else ["llm_reasoning"]
                    ),
                )
            )
        return recommendations, ["Built outfit_recommendations from legacy recommended_outfit_ids."]

    @staticmethod
    def _parse_json_payload(raw_content: str, *, intent: AdelleIntent | None = None) -> dict[str, Any]:
        """Extract and parse JSON from raw LLM output."""
        stripped = raw_content.strip()
        if not stripped:
            raise InvalidAIResponseError(details={"reason": "Empty LLM response."})

        candidates: list[str] = [stripped]
        code_block_match = _JSON_CODE_BLOCK_PATTERN.search(stripped)
        if code_block_match:
            candidates.insert(0, code_block_match.group(1).strip())

        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidates.append(stripped[start : end + 1])

        for candidate in candidates:
            try:
                payload = json.loads(candidate)
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                return payload

        if intent == AdelleIntent.STYLE_QUESTION:
            return {"assistant_message": stripped, "confidence": 0.7}

        raise InvalidAIResponseError(
            details={"category": "json_parsing", "reason": "invalid_json_object"},
        )

    @staticmethod
    def _filter_known_ids(
        values: list[UUID],
        allowed_ids: frozenset[UUID],
    ) -> tuple[list[UUID], list[UUID]]:
        """Keep only IDs present in the allowlist."""
        kept: list[UUID] = []
        removed: list[UUID] = []
        for value in values:
            if value in allowed_ids:
                kept.append(value)
            else:
                removed.append(value)
        return kept, removed

    @staticmethod
    def _filter_known_id_list(values: list[UUID], allowed_ids: frozenset[UUID]) -> list[UUID]:
        return [value for value in values if value in allowed_ids]

    @staticmethod
    def _dedupe_preserve_order(values: list[UUID]) -> list[UUID]:
        """Remove duplicate UUIDs while preserving first occurrence order."""
        seen: set[UUID] = set()
        deduped: list[UUID] = []
        for value in values:
            if value in seen:
                continue
            seen.add(value)
            deduped.append(value)
        return deduped

    @staticmethod
    def _sanitize_explanations(
        explanations: list[RecommendationExplanation],
        *,
        allowed_item_ids: frozenset[UUID],
        allowed_outfit_ids: frozenset[UUID],
    ) -> tuple[list[RecommendationExplanation], bool, list[str]]:
        """Drop explanations that reference unknown wardrobe entities."""
        sanitized: list[RecommendationExplanation] = []
        repaired = False
        errors: list[str] = []

        for explanation in explanations:
            if explanation.item_id is not None and explanation.item_id not in allowed_item_ids:
                repaired = True
                errors.append("Removed explanation with unknown item_id.")
                continue
            if explanation.outfit_id is not None and explanation.outfit_id not in allowed_outfit_ids:
                repaired = True
                errors.append("Removed explanation with unknown outfit_id.")
                continue
            sanitized.append(
                RecommendationExplanation(
                    item_id=explanation.item_id,
                    outfit_id=explanation.outfit_id,
                    explanation=explanation.explanation.strip()
                    or "Recommendation grounded in wardrobe context.",
                    colors_influenced=list(explanation.colors_influenced),
                    style_profiles_used=list(explanation.style_profiles_used),
                    preferences_considered=list(explanation.preferences_considered),
                    generated_from=ResponseValidator._sanitize_sources(explanation.generated_from),
                )
            )

        return sanitized, repaired, errors

    @staticmethod
    def _ensure_recommendation_explanations(
        *,
        item_ids: list[UUID],
        outfit_ids: list[UUID],
        item_recommendations: list[ItemRecommendationDetail],
        outfit_recommendations: list[OutfitRecommendationDetail],
        shopping_recommendations: list[ShoppingRecommendation],
        existing_explanations: list[RecommendationExplanation],
        intent: AdelleIntent,
    ) -> tuple[list[RecommendationExplanation], bool]:
        """Add generic explanations when recommendations lack reasoning."""
        explanations = list(existing_explanations)
        explained_items = {
            entry.item_id for entry in explanations if entry.item_id is not None
        }
        explained_outfits = {
            entry.outfit_id for entry in explanations if entry.outfit_id is not None
        }
        added = False

        for recommendation in item_recommendations:
            if recommendation.item_id in explained_items:
                continue
            explanations.append(
                RecommendationExplanation(
                    item_id=recommendation.item_id,
                    explanation=recommendation.explanation,
                    colors_influenced=list(recommendation.colors_considered),
                    style_profiles_used=list(recommendation.style_profiles_used),
                    preferences_considered=list(recommendation.preferences_considered),
                    generated_from=list(recommendation.generated_from),
                )
            )
            added = True

        for recommendation in outfit_recommendations:
            if recommendation.outfit_id in explained_outfits:
                continue
            explanations.append(
                RecommendationExplanation(
                    outfit_id=recommendation.outfit_id,
                    explanation=recommendation.explanation,
                    colors_influenced=list(recommendation.colors_considered),
                    style_profiles_used=list(recommendation.style_profiles_used),
                    preferences_considered=list(recommendation.preferences_considered),
                    generated_from=list(recommendation.generated_from),
                )
            )
            added = True

        for item_id in item_ids:
            if item_id in explained_items:
                continue
            if any(entry.item_id == item_id for entry in item_recommendations):
                continue
            explanations.append(
                RecommendationExplanation(
                    item_id=item_id,
                    explanation=(
                        "Selected because it fits the current styling request and the user's wardrobe."
                    ),
                    generated_from=["llm_reasoning"],
                )
            )
            added = True

        for outfit_id in outfit_ids:
            if outfit_id in explained_outfits:
                continue
            if any(entry.outfit_id == outfit_id for entry in outfit_recommendations):
                continue
            explanations.append(
                RecommendationExplanation(
                    outfit_id=outfit_id,
                    explanation=(
                        "Selected because this saved outfit matches the requested occasion and style."
                    ),
                    generated_from=["llm_reasoning"],
                )
            )
            added = True

        if intent == AdelleIntent.SHOPPING_RECOMMENDATION and shopping_recommendations:
            has_general = any(
                entry.item_id is None and entry.outfit_id is None for entry in explanations
            )
            if not has_general:
                explanations.append(
                    RecommendationExplanation(
                        explanation=(
                            "Shopping suggestions are grounded in category and color gaps in the wardrobe."
                        ),
                        generated_from=["wardrobe_statistics", "llm_reasoning"],
                    )
                )
                added = True

        return explanations, added

    @staticmethod
    def _sanitize_match_factors(values: list[str]) -> list[str]:
        return [value for value in values if value in KNOWN_MATCH_FACTORS]

    @staticmethod
    def _sanitize_sources(values: list[str]) -> list[str]:
        if not values:
            return ["llm_reasoning"]
        sanitized = [value for value in values if value in KNOWN_RECOMMENDATION_SOURCES]
        return sanitized or ["llm_reasoning"]

    @staticmethod
    def _sanitize_priority(value: RecommendationPriority | str) -> RecommendationPriority:
        if isinstance(value, RecommendationPriority):
            return value
        normalized = str(value).strip().lower()
        for priority in RecommendationPriority:
            if priority.value == normalized:
                return priority
        return RecommendationPriority.MEDIUM

    @staticmethod
    def _normalize_confidence(value: float | None) -> float | None:
        """Clamp confidence into the valid range when present."""
        if value is None:
            return None
        return max(0.0, min(1.0, float(value)))

    @staticmethod
    def _requires_recommendations(intent: AdelleIntent) -> bool:
        """Return True when an intent expects actionable recommendation content."""
        return intent in {
            AdelleIntent.OUTFIT_RECOMMENDATION,
            AdelleIntent.SHOPPING_RECOMMENDATION,
            AdelleIntent.ITEM_EVALUATION,
        }

    @staticmethod
    def _has_actionable_output(output: AdellePromptOutput) -> bool:
        """Return True when the response contains recommendation signals."""
        return bool(
            output.recommended_item_ids
            or output.recommended_outfit_ids
            or output.item_recommendations
            or output.outfit_recommendations
            or output.generated_outfit
            or output.shopping_recommendations
            or output.explanations
            or output.missing_categories
            or output.assistant_message.strip()
        )
