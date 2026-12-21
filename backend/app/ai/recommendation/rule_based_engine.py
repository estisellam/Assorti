"""Deterministic outfit candidate generation from owned wardrobe items."""

from __future__ import annotations

import itertools
import logging
import os
from uuid import UUID

from app.ai.intelligence.schemas import StylistBrief
from app.ai.recommendation.engine import OutfitCandidate
from app.ai.recommendation.outfit_clustering import select_diverse_candidates
from app.ai.schemas.wardrobe_context import diversity_history
from app.ai.recommendation.outfit_diversity import (
    DiversityContext,
    build_diversity_context,
    candidate_diversity_rank_key,
    compute_diversity_adjustment,
    wants_repeat_outfit,
)
from app.ai.recommendation.outfit_engine_diagnostics import (
    GarmentRejection,
    OutfitEngineDiagnostics,
)
from app.ai.recommendation.outfit_engine_trace import CandidateTraceEntry
from app.ai.recommendation.engine_buckets import OPTIONAL_BUCKETS, engine_bucket
from app.ai.recommendation.outfit_engine_scoring import normalize_outfit_engine_score
from app.ai.recommendation.outfit_item_scorer import OutfitScoringContext, score_item, score_outfit_combination
from app.ai.recommendation.outfit_validator import (
    category_bucket,
    filter_exclusive_valid_candidates,
    validate_outfit,
    validate_outfit_structure,
)
from app.ai.recommendation.user_outfit_constraints import (
    UserOutfitConstraints,
    candidate_satisfies_constraints,
    hard_constraint_failure_reason,
    has_hard_constraints,
)
from app.ai.schemas.wardrobe_context import WardrobeContext, WardrobeItemContext
from app.ai.wardrobe_index.schemas import WardrobeIndex

logger = logging.getLogger(__name__)


class RuleBasedOutfitCandidateEngine:
    """Generate outfit combinations using structured wardrobe metadata."""

    _TOP_K_PER_BUCKET: int = 15
    _TOP_K_OPTIONAL: int = 3
    _MAX_CLASSIC_COMBINATIONS: int = 180
    _MAX_LAYERED_COMBINATIONS: int = 96
    _MAX_OUTER_VARIANTS: int = 5
    _INTERNAL_POOL_SIZE: int = 30
    last_diagnostics: OutfitEngineDiagnostics | None = None
    last_candidate_traces: list[CandidateTraceEntry] = []

    def generate_candidates(
        self,
        *,
        wardrobe_context: WardrobeContext,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: StylistBrief | None = None,
        footwear_preference: str | None = None,
        color_constraints: tuple[str, ...] = (),
        user_constraints: UserOutfitConstraints | None = None,
        wardrobe_index: WardrobeIndex | None = None,
        limit: int = 5,
    ) -> list[OutfitCandidate]:
        candidates, _diagnostics = self._build_ranked_candidates(
            wardrobe_context=wardrobe_context,
            occasion=occasion,
            season=season,
            style=style,
            stylist_brief=stylist_brief,
            footwear_preference=footwear_preference,
            color_constraints=color_constraints,
            user_constraints=user_constraints,
            wardrobe_index=wardrobe_index,
        )
        if limit <= 0:
            return []
        if len(candidates) <= limit:
            return candidates
        explore = bool(user_constraints and user_constraints.surprise_mode)
        engine_items = _resolve_engine_items(wardrobe_context, wardrobe_index)
        return select_diverse_candidates(
            candidates,
            items_by_id={item.id: item for item in engine_items},
            pool_size=self._INTERNAL_POOL_SIZE,
            select_count=limit,
            explore=explore,
        )

    def generate_best(
        self,
        *,
        wardrobe_context: WardrobeContext,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: StylistBrief | None = None,
        footwear_preference: str | None = None,
        color_constraints: tuple[str, ...] = (),
        wardrobe_index: WardrobeIndex | None = None,
    ) -> OutfitCandidate | None:
        candidates = self.generate_candidates(
            wardrobe_context=wardrobe_context,
            occasion=occasion,
            season=season,
            style=style,
            stylist_brief=stylist_brief,
            footwear_preference=footwear_preference,
            color_constraints=color_constraints,
            user_constraints=None,
            wardrobe_index=wardrobe_index,
            limit=1,
        )
        return candidates[0] if candidates else None

    def _build_ranked_candidates(
        self,
        *,
        wardrobe_context: WardrobeContext,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: StylistBrief | None,
        footwear_preference: str | None,
        color_constraints: tuple[str, ...],
        user_constraints: UserOutfitConstraints | None = None,
        wardrobe_index: WardrobeIndex | None = None,
    ) -> tuple[list[OutfitCandidate], OutfitEngineDiagnostics]:
        database_item_count = (
            wardrobe_index.total_items
            if wardrobe_index is not None
            else wardrobe_context.wardrobe_summary.total_items
        )
        diagnostics = OutfitEngineDiagnostics(
            database_item_count=database_item_count,
        )
        items = _resolve_engine_items(wardrobe_context, wardrobe_index)
        diagnostics.engine_item_count = len(items)
        if not items:
            diagnostics.failure_reason = "no_items_loaded"
            self.last_diagnostics = diagnostics
            diagnostics.log_summary()
            return [], diagnostics

        constraints = user_constraints or UserOutfitConstraints()
        effective_color_constraints = tuple(
            dict.fromkeys((*color_constraints, *constraints.requested_colors))
        )
        self._active_constraints = constraints
        try:
            return self._build_ranked_candidates_body(
                wardrobe_context=wardrobe_context,
                occasion=occasion,
                season=season,
                style=style,
                stylist_brief=stylist_brief,
                footwear_preference=footwear_preference,
                color_constraints=effective_color_constraints,
                constraints=constraints,
                diagnostics=diagnostics,
                items=items,
            )
        finally:
            if hasattr(self, "_active_constraints"):
                del self._active_constraints

    def _build_ranked_candidates_body(
        self,
        *,
        wardrobe_context: WardrobeContext,
        occasion: str | None,
        season: str | None,
        style: str | None,
        stylist_brief: StylistBrief | None,
        footwear_preference: str | None,
        color_constraints: tuple[str, ...],
        constraints: UserOutfitConstraints,
        diagnostics: OutfitEngineDiagnostics,
        items: list[WardrobeItemContext],
    ) -> tuple[list[OutfitCandidate], OutfitEngineDiagnostics]:
        items_by_id = {item.id: item for item in items}
        from app.ai.recommendation.user_outfit_constraints import heels_must_include_conflict

        if heels_must_include_conflict(constraints, items_by_id):
            diagnostics.failure_reason = "heels_must_include_conflict"
            self.last_diagnostics = diagnostics
            return [], diagnostics
        repeat_requested = wants_repeat_outfit(history=wardrobe_context.conversation_history)
        diversity_context = build_diversity_context(
            diversity_history(wardrobe_context),
            items_by_id=items_by_id,
            repeat_requested=repeat_requested,
        )

        creativity = stylist_brief.creativity_level if stylist_brief is not None else None
        from app.ai.styling.personalization import attribute_delta_from_profile, color_delta_from_profile

        scoring_context = OutfitScoringContext(
            occasion=occasion,
            season=season,
            style=style,
            creativity_level=creativity,
            footwear_preference=footwear_preference,
            color_constraints=color_constraints,
            color_strategy=stylist_brief.color_strategy if stylist_brief is not None else None,
            color_emphasis=stylist_brief.color_emphasis if stylist_brief is not None else 0.35,
            recent_garment_usage=diversity_context.garment_usage_counts,
            required_item_ids=constraints.required_item_ids,
            excluded_colors=constraints.excluded_colors,
            no_heels=constraints.no_heels,
            surprise_mode=constraints.surprise_mode,
            require_footwear=constraints.require_complete_outfit,
            color_preference_delta=color_delta_from_profile(wardrobe_context.user_preference_profile) or None,
            attribute_preference_delta=attribute_delta_from_profile(wardrobe_context.user_preference_profile) or None,
            temperature_intent=constraints.temperature_intent,
            weather_intent=constraints.weather_intent,
        )
        if stylist_brief is not None and stylist_brief.color_strategy:
            diagnostics.color_strategy = stylist_brief.color_strategy_label or stylist_brief.color_strategy
            diagnostics.color_strategy_reason = stylist_brief.color_strategy_reason

        buckets: dict[str, list[WardrobeItemContext]] = {}
        for item in items:
            bucket = category_bucket(item.category, item.name, metadata=item.fashion_metadata)
            buckets.setdefault(bucket, []).append(item)
            if bucket == "other":
                diagnostics.garment_rejections.append(
                    GarmentRejection(
                        item_id=item.id,
                        item_name=item.name,
                        category=item.category,
                        reason="unsupported_category",
                    )
                )

        footwear_available = bool(buckets.get("shoe"))
        if footwear_available and not scoring_context.require_footwear:
            scoring_context = OutfitScoringContext(
                occasion=scoring_context.occasion,
                season=scoring_context.season,
                style=scoring_context.style,
                formality=scoring_context.formality,
                creativity_level=scoring_context.creativity_level,
                footwear_preference=scoring_context.footwear_preference,
                color_constraints=scoring_context.color_constraints,
                color_strategy=scoring_context.color_strategy,
                color_emphasis=scoring_context.color_emphasis,
                recent_garment_usage=scoring_context.recent_garment_usage,
                required_item_ids=scoring_context.required_item_ids,
                excluded_colors=scoring_context.excluded_colors,
                no_heels=scoring_context.no_heels,
                surprise_mode=scoring_context.surprise_mode,
                require_footwear=True,
                color_preference_delta=scoring_context.color_preference_delta,
                attribute_preference_delta=scoring_context.attribute_preference_delta,
                temperature_intent=scoring_context.temperature_intent,
                weather_intent=scoring_context.weather_intent,
            )

        diagnostics.bucket_counts = {
            bucket: len(bucket_items) for bucket, bucket_items in buckets.items()
        }

        for bucket_items in buckets.values():
            bucket_items.sort(
                key=lambda entry: _bucket_item_rank(entry, scoring_context),
                reverse=True,
            )

        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]] = {}
        candidates: list[OutfitCandidate] = []
        self._candidate_traces = []
        candidates.extend(
            self._build_locked_slot_candidates(
                buckets=buckets,
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                constraints=constraints,
                items_by_id=items_by_id,
                diagnostics=diagnostics,
            )
        )
        if not scoring_context.require_footwear:
            candidates.extend(
                self._build_dress_only_candidates(
                    buckets.get("dress", [])[: self._TOP_K_PER_BUCKET],
                    scoring_context=scoring_context,
                    diversity_context=diversity_context,
                    diversity_meta=diversity_meta,
                    diagnostics=diagnostics,
                )
            )
        candidates.extend(
            self._build_bucket_candidates(
                buckets.get("dress", [])[: self._TOP_K_PER_BUCKET],
                buckets.get("shoe", [])[: self._TOP_K_PER_BUCKET],
                buckets.get("outer", [])[: self._TOP_K_PER_BUCKET],
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                template="dress_look",
                include_outer=False,
                diagnostics=diagnostics,
            )
        )
        candidates.extend(
            self._build_bucket_candidates(
                buckets.get("dress", [])[: self._TOP_K_PER_BUCKET],
                buckets.get("shoe", [])[: self._TOP_K_PER_BUCKET],
                buckets.get("outer", [])[: self._TOP_K_PER_BUCKET],
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                template="dress_with_layer",
                include_outer=True,
                diagnostics=diagnostics,
            )
        )
        candidates.extend(
            self._build_classic_candidates(
                tops=buckets.get("top", [])[: self._TOP_K_PER_BUCKET],
                bottoms=buckets.get("bottom", [])[: self._TOP_K_PER_BUCKET],
                shoes=buckets.get("shoe", [])[: self._TOP_K_PER_BUCKET],
                outers=buckets.get("outer", [])[: self._TOP_K_PER_BUCKET],
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                diagnostics=diagnostics,
            )
        )
        candidates.extend(
            self._build_semantic_layered_candidates(
                tops=buckets.get("top", [])[: self._TOP_K_PER_BUCKET],
                bottoms=buckets.get("bottom", [])[: self._TOP_K_PER_BUCKET],
                shoes=buckets.get("shoe", [])[: self._TOP_K_PER_BUCKET],
                outers=buckets.get("outer", [])[: self._TOP_K_PER_BUCKET],
                dresses=buckets.get("dress", [])[: self._TOP_K_PER_BUCKET],
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                diagnostics=diagnostics,
            )
        )

        if not candidates:
            if has_hard_constraints(constraints):
                diagnostics.failure_reason = hard_constraint_failure_reason(constraints)
            else:
                diagnostics.failure_reason = diagnostics.primary_failure_reason(
                    require_footwear=constraints.require_complete_outfit,
                )
            candidates.extend(
                self._build_structural_fallback_candidates(
                    buckets=buckets,
                    scoring_context=scoring_context,
                    diversity_context=diversity_context,
                    diversity_meta=diversity_meta,
                    constraints=constraints,
                    diagnostics=diagnostics,
                    items_by_id=items_by_id,
                )
            )

        if not candidates:
            diagnostics.failure_reason = diagnostics.primary_failure_reason(
                require_footwear=constraints.require_complete_outfit,
            )

        candidates = self._extend_candidates_with_optional_buckets(
            candidates,
            buckets=buckets,
            items_by_id=items_by_id,
            scoring_context=scoring_context,
            diversity_context=diversity_context,
            diversity_meta=diversity_meta,
            diagnostics=diagnostics,
        )

        candidates.sort(
            key=lambda candidate: candidate_diversity_rank_key(
                score=candidate.score,
                penalty=diversity_meta.get(candidate.item_ids, (0.0, 0.0))[0],
                bonus=diversity_meta.get(candidate.item_ids, (0.0, 0.0))[1],
            ),
            reverse=True,
        )
        deduped = _dedupe_candidates(candidates)
        if has_hard_constraints(constraints):
            constrained = [
                candidate
                for candidate in deduped
                if candidate_satisfies_constraints(
                    candidate.item_ids,
                    constraints=constraints,
                    items_by_id=items_by_id,
                )
            ]
            if constrained:
                deduped = constrained
            else:
                diagnostics.failure_reason = hard_constraint_failure_reason(constraints)
                fallback = self._build_structural_fallback_candidates(
                    buckets=buckets,
                    scoring_context=scoring_context,
                    diversity_context=diversity_context,
                    diversity_meta=diversity_meta,
                    constraints=constraints,
                    diagnostics=diagnostics,
                    items_by_id=items_by_id,
                    require_constraint_match=True,
                )
                if fallback:
                    deduped = fallback
                else:
                    deduped = []
        # Final exclusive-category gate: reject duplicates / dress conflicts and
        # incomplete structures, then keep the next highest-scoring valid
        # candidate. Never repair via LLM.
        before_exclusive = len(deduped)
        deduped = filter_exclusive_valid_candidates(deduped, items_by_id=items_by_id)
        if before_exclusive and not deduped:
            diagnostics.failure_reason = "exclusive_category_violation"
        before_structure = len(deduped)
        deduped = _filter_structurally_valid_candidates(
            deduped,
            items_by_id=items_by_id,
            require_footwear=scoring_context.require_footwear,
        )
        if before_structure and not deduped:
            diagnostics.failure_reason = "missing_footwear" if scoring_context.require_footwear else "invalid_outfit_structure"
        if deduped:
            winner = deduped[0]
            diagnostics.selected_candidate_ids = winner.item_ids
            diagnostics.selected_candidate_score = winner.score
            diagnostics.failure_reason = None
            if (
                "missing_footwear_compromise" in winner.rationale_tags
                and not diagnostics.compromise_reasons
            ):
                diagnostics.compromise_reasons = ("missing_footwear",)
        else:
            diagnostics.failure_reason = diagnostics.failure_reason or diagnostics.primary_failure_reason(
                require_footwear=constraints.require_complete_outfit,
            )
        self.last_diagnostics = diagnostics
        self.last_candidate_traces = getattr(self, "_candidate_traces", [])
        diagnostics.log_summary()
        return deduped, diagnostics

    def _build_dress_only_candidates(
        self,
        dresses: list[WardrobeItemContext],
        *,
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        diagnostics: OutfitEngineDiagnostics,
    ) -> list[OutfitCandidate]:
        candidates: list[OutfitCandidate] = []
        for dress in dresses:
            candidate = self._evaluate_candidate(
                (dress,),
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                tags=("dress_only",),
                diagnostics=diagnostics,
            )
            if candidate is not None:
                candidates.append(candidate)
        return candidates

    def _build_classic_candidates(
        self,
        *,
        tops: list[WardrobeItemContext],
        bottoms: list[WardrobeItemContext],
        shoes: list[WardrobeItemContext],
        outers: list[WardrobeItemContext],
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        diagnostics: OutfitEngineDiagnostics,
    ) -> list[OutfitCandidate]:
        candidates: list[OutfitCandidate] = []
        if not (tops and bottoms):
            return candidates

        require_footwear = scoring_context.require_footwear
        # Incomplete separates (no shoes) are only a compromise when the wardrobe has no footwear.
        if not require_footwear:
            for top, bottom in itertools.islice(
                itertools.product(tops, bottoms),
                0,
                self._MAX_CLASSIC_COMBINATIONS,
            ):
                candidate = self._evaluate_candidate(
                    (top, bottom),
                    scoring_context=scoring_context,
                    diversity_context=diversity_context,
                    diversity_meta=diversity_meta,
                    tags=("classic_combination", "missing_footwear_compromise"),
                    diagnostics=diagnostics,
                )
                if candidate is not None:
                    candidates.append(candidate)

        if require_footwear and not shoes:
            return candidates
        if not shoes:
            return candidates

        for top, bottom, shoe in itertools.islice(
            itertools.product(tops, bottoms, shoes),
            0,
            self._MAX_CLASSIC_COMBINATIONS,
        ):
            candidate = self._evaluate_candidate(
                (top, bottom, shoe),
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                tags=("classic_combination",),
                diagnostics=diagnostics,
            )
            if candidate is not None:
                candidates.append(candidate)

        if outers:
            for top, bottom, shoe, outer in itertools.islice(
                itertools.product(tops, bottoms, shoes, outers),
                0,
                self._MAX_LAYERED_COMBINATIONS,
            ):
                candidate = self._evaluate_candidate(
                    (top, bottom, shoe, outer),
                    scoring_context=scoring_context,
                    diversity_context=diversity_context,
                    diversity_meta=diversity_meta,
                    tags=("layered_look",),
                    diagnostics=diagnostics,
                )
                if candidate is not None:
                    candidates.append(candidate)
        return candidates

    def _build_bucket_candidates(
        self,
        primary: list[WardrobeItemContext],
        shoes: list[WardrobeItemContext],
        outers: list[WardrobeItemContext],
        *,
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        template: str,
        include_outer: bool,
        diagnostics: OutfitEngineDiagnostics,
    ) -> list[OutfitCandidate]:
        candidates: list[OutfitCandidate] = []
        if not (primary and shoes):
            return candidates
        for main, shoe in itertools.product(primary, shoes):
            pieces = (main, shoe)
            if include_outer and outers:
                for outer in outers[: self._MAX_OUTER_VARIANTS]:
                    candidate = self._evaluate_candidate(
                        (*pieces, outer),
                        scoring_context=scoring_context,
                        diversity_context=diversity_context,
                        diversity_meta=diversity_meta,
                        tags=(template,),
                        diagnostics=diagnostics,
                    )
                    if candidate is not None:
                        candidates.append(candidate)
            else:
                candidate = self._evaluate_candidate(
                    pieces,
                    scoring_context=scoring_context,
                    diversity_context=diversity_context,
                    diversity_meta=diversity_meta,
                    tags=(template,),
                    diagnostics=diagnostics,
                )
                if candidate is not None:
                    candidates.append(candidate)
        return candidates

    def _build_semantic_layered_candidates(
        self,
        *,
        tops: list[WardrobeItemContext],
        bottoms: list[WardrobeItemContext],
        shoes: list[WardrobeItemContext],
        outers: list[WardrobeItemContext],
        dresses: list[WardrobeItemContext],
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        diagnostics: OutfitEngineDiagnostics,
    ) -> list[OutfitCandidate]:
        """Compose semantic layers before Fashion AI sees them."""
        if (not tops and not dresses) or (scoring_context.require_footwear and not shoes):
            return []
        from app.ai.recommendation.garment_semantics import can_layer_over, resolve_garment_semantics

        top_layers = [*tops, *outers]
        bases = [
            item
            for item in tops
            if "base" in resolve_garment_semantics(item).layer_capabilities
        ]
        mids = [
            item
            for item in top_layers
            if "mid" in resolve_garment_semantics(item).layer_capabilities
        ]
        outer_layers = [
            item
            for item in outers
            if "outer" in resolve_garment_semantics(item).layer_capabilities
        ]
        footwear = shoes if shoes else [None]
        candidates: list[OutfitCandidate] = []

        def _add(pieces: tuple[WardrobeItemContext, ...], tags: tuple[str, ...]) -> None:
            candidate = self._evaluate_candidate(
                pieces,
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                tags=tags,
                diagnostics=diagnostics,
            )
            if candidate is not None:
                candidates.append(candidate)

        if bases and bottoms:
            for base, layer, bottom, shoe in itertools.islice(
                itertools.product(bases, [*mids, *outer_layers], bottoms, footwear),
                0,
                self._MAX_LAYERED_COMBINATIONS,
            ):
                if base.id == layer.id:
                    continue
                if not can_layer_over(resolve_garment_semantics(base), resolve_garment_semantics(layer)):
                    continue
                pieces = (base, layer, bottom) if shoe is None else (base, layer, bottom, shoe)
                _add(pieces, ("semantic_layered_look",))

            if mids and outer_layers:
                for base, mid, outer, bottom, shoe in itertools.islice(
                    itertools.product(bases, mids, outer_layers, bottoms, footwear),
                    0,
                    self._MAX_LAYERED_COMBINATIONS,
                ):
                    if len({base.id, mid.id, outer.id}) < 3:
                        continue
                    base_sem = resolve_garment_semantics(base)
                    mid_sem = resolve_garment_semantics(mid)
                    outer_sem = resolve_garment_semantics(outer)
                    if not can_layer_over(base_sem, mid_sem):
                        continue
                    if not can_layer_over(mid_sem, outer_sem):
                        continue
                    pieces = (base, mid, outer, bottom) if shoe is None else (base, mid, outer, bottom, shoe)
                    _add(pieces, ("semantic_layered_look", "layered_look"))

        if dresses and (mids or outer_layers):
            for dress, layer, shoe in itertools.islice(
                itertools.product(dresses, [*mids, *outer_layers], footwear),
                0,
                self._MAX_LAYERED_COMBINATIONS,
            ):
                if dress.id == layer.id:
                    continue
                if not can_layer_over(resolve_garment_semantics(dress), resolve_garment_semantics(layer)):
                    continue
                pieces = (dress, layer) if shoe is None else (dress, layer, shoe)
                _add(pieces, ("semantic_dress_layer", "layered_look"))
        return candidates

    def _build_locked_slot_candidates(
        self,
        *,
        buckets: dict[str, list[WardrobeItemContext]],
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        constraints: UserOutfitConstraints,
        items_by_id: dict[UUID, WardrobeItemContext],
        diagnostics: OutfitEngineDiagnostics,
    ) -> list[OutfitCandidate]:
        """Keep locked garments and only rescore the requested slot (usually shoes)."""
        if not constraints.locked_item_ids:
            return []
        locked_pieces = [
            items_by_id[item_id]
            for item_id in constraints.locked_item_ids
            if item_id in items_by_id
        ]
        if not locked_pieces:
            return []
        target_slots = ()
        if constraints.refinement is not None:
            target_slots = constraints.refinement.target_slots
        if not target_slots or "shoes" in target_slots:
            pool: list[WardrobeItemContext | None] = buckets.get("shoe", [])[: self._TOP_K_PER_BUCKET]
        elif "outerwear" in target_slots:
            pool = [None, *buckets.get("outer", [])[: self._MAX_OUTER_VARIANTS]]
        elif "bag" in target_slots:
            pool = buckets.get("bag", [])[: self._TOP_K_PER_BUCKET]
        else:
            return []
        excluded = set(constraints.excluded_item_ids)
        candidates: list[OutfitCandidate] = []
        for replacement in pool:
            if replacement is None:
                pieces = tuple(locked_pieces)
            elif replacement.id in excluded or replacement.id in constraints.locked_item_ids:
                continue
            else:
                pieces = tuple([*locked_pieces, replacement])
            candidate = self._evaluate_candidate(
                pieces,
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                tags=("locked_slot_swap",),
                diagnostics=diagnostics,
            )
            if candidate is not None:
                candidates.append(candidate)
        return candidates

    def _evaluate_candidate(
        self,
        pieces: tuple[WardrobeItemContext, ...],
        *,
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        tags: tuple[str, ...],
        diagnostics: OutfitEngineDiagnostics,
    ) -> OutfitCandidate | None:
        valid, reasons = validate_outfit(pieces, context=scoring_context)
        piece_names = tuple(item.name for item in pieces)
        if not valid:
            diagnostics.record_candidate_rejection(reasons, piece_names=piece_names)
            self._candidate_traces.append(
                CandidateTraceEntry(
                    item_ids=tuple(item.id for item in pieces),
                    piece_names=piece_names,
                    score=None,
                    accepted=False,
                    rejection_rules=reasons,
                    rationale_tags=tags,
                )
            )
            return None
        diagnostics.record_candidate_accepted()
        from app.ai.recommendation.outfit_item_scorer import score_outfit_breakdown

        score_breakdown = score_outfit_breakdown(pieces, scoring_context)
        raw_score = round(sum(score_breakdown.values()), 3)
        from app.ai.recommendation.garment_semantics import semantic_reason_tags

        semantic_tags = semantic_reason_tags(pieces)
        if os.environ.get("ADELLE_SCORE_DIAGNOSTICS") == "1":
            from app.ai.recommendation.outfit_item_scorer import score_item_breakdown

            logger.info(
                "outfit_score_breakdown pieces=%s total=%s outfit_parts=%s item_parts=%s",
                piece_names,
                raw_score,
                score_breakdown,
                [score_item_breakdown(piece, scoring_context) for piece in pieces],
            )
        if "dress_only" in tags:
            raw_score -= 0.75
            if scoring_context.require_footwear:
                raw_score -= 8.0
        if "missing_footwear_compromise" in tags:
            raw_score -= 4.0
        penalty, bonus = compute_diversity_adjustment(pieces, diversity_context)
        from app.ai.recommendation.outfit_refinement import refinement_score_adjustment

        active_constraints = getattr(self, "_active_constraints", None) or UserOutfitConstraints()
        raw_score += refinement_score_adjustment(
            item_ids=tuple(item.id for item in pieces),
            refinement=active_constraints.refinement,
        )
        final_score = normalize_outfit_engine_score(raw_score + bonus, penalty=penalty)
        item_ids = tuple(item.id for item in pieces)
        diversity_meta[item_ids] = (penalty, bonus)
        self._candidate_traces.append(
            CandidateTraceEntry(
                item_ids=item_ids,
                piece_names=piece_names,
                score=final_score,
                accepted=True,
                rationale_tags=tags,
                score_breakdown=score_breakdown,
            )
        )
        return OutfitCandidate(
            item_ids=item_ids,
            score=final_score,
            rationale_tags=tuple(dict.fromkeys((*tags, *semantic_tags))),
        )

    def _evaluate_best_effort_candidate(
        self,
        pieces: tuple[WardrobeItemContext, ...],
        *,
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        tags: tuple[str, ...],
        diagnostics: OutfitEngineDiagnostics,
        constraints: UserOutfitConstraints | None = None,
    ) -> OutfitCandidate | None:
        """Accept the closest wearable combination when soft validation rejects everything."""
        require_footwear = bool(
            getattr(scoring_context, "require_footwear", False)
            or constraints.require_complete_outfit
            if constraints is not None
            else getattr(scoring_context, "require_footwear", False)
        )
        valid, reasons = validate_outfit_structure(pieces, require_footwear=require_footwear)
        piece_names = tuple(item.name for item in pieces)
        if not valid:
            diagnostics.record_candidate_rejection(reasons, piece_names=piece_names)
            self._candidate_traces.append(
                CandidateTraceEntry(
                    item_ids=tuple(item.id for item in pieces),
                    piece_names=piece_names,
                    score=None,
                    accepted=False,
                    rejection_rules=reasons,
                    rationale_tags=tags,
                )
            )
            return None
        diagnostics.record_candidate_accepted()
        raw_score = score_outfit_combination(pieces, scoring_context)
        from app.ai.recommendation.garment_semantics import semantic_reason_tags

        semantic_tags = semantic_reason_tags(pieces)
        penalty, bonus = compute_diversity_adjustment(pieces, diversity_context)
        from app.ai.recommendation.outfit_refinement import refinement_score_adjustment

        constraints = constraints or UserOutfitConstraints()
        raw_score += refinement_score_adjustment(
            item_ids=tuple(item.id for item in pieces),
            refinement=constraints.refinement,
        )
        final_score = normalize_outfit_engine_score(raw_score + bonus, penalty=penalty)
        item_ids = tuple(item.id for item in pieces)
        diversity_meta[item_ids] = (penalty, bonus)
        self._candidate_traces.append(
            CandidateTraceEntry(
                item_ids=item_ids,
                piece_names=piece_names,
                score=final_score,
                accepted=True,
                rationale_tags=tags,
            )
        )
        return OutfitCandidate(
            item_ids=item_ids,
            score=final_score,
            rationale_tags=tuple(dict.fromkeys((*tags, *semantic_tags))),
        )

    def _build_structural_fallback_candidates(
        self,
        *,
        buckets: dict[str, list[WardrobeItemContext]],
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        constraints: UserOutfitConstraints,
        diagnostics: OutfitEngineDiagnostics,
        items_by_id: dict[UUID, WardrobeItemContext],
        require_constraint_match: bool = False,
    ) -> list[OutfitCandidate]:
        """Rank every structurally valid wardrobe combination and return the best."""
        combinations = self._enumerate_structural_combinations(
            buckets=buckets,
            require_footwear=scoring_context.require_footwear or constraints.require_complete_outfit,
        )
        if not combinations:
            return []

        ranked: list[OutfitCandidate] = []
        for pieces in combinations:
            candidate = self._evaluate_best_effort_candidate(
                pieces,
                scoring_context=scoring_context,
                diversity_context=diversity_context,
                diversity_meta=diversity_meta,
                tags=("structural_fallback",),
                diagnostics=diagnostics,
                constraints=constraints,
            )
            if candidate is None:
                continue
            if require_constraint_match and not candidate_satisfies_constraints(
                candidate.item_ids,
                constraints=constraints,
                items_by_id=items_by_id,
            ):
                continue
            ranked.append(candidate)

        if not ranked:
            return []

        ranked.sort(key=lambda entry: entry.score, reverse=True)
        diagnostics.fallback_used = True
        winner = ranked[0]
        compromise_reasons: list[str] = []
        winner_buckets = {
            category_bucket(
                items_by_id[item_id].category,
                items_by_id[item_id].name,
                metadata=items_by_id[item_id].fashion_metadata,
            )
            for item_id in winner.item_ids
            if item_id in items_by_id
        }
        if "shoe" not in winner_buckets and not constraints.require_complete_outfit:
            compromise_reasons.append("missing_footwear")
        winner_tags = list(winner.rationale_tags)
        if compromise_reasons:
            diagnostics.compromise_reasons = tuple(compromise_reasons)
            if "missing_footwear" in compromise_reasons and "missing_footwear_compromise" not in winner_tags:
                winner_tags.append("missing_footwear_compromise")
        if has_hard_constraints(constraints) and not candidate_satisfies_constraints(
            winner.item_ids,
            constraints=constraints,
            items_by_id=items_by_id,
        ):
            constraint_reason = hard_constraint_failure_reason(constraints)
            diagnostics.compromise_reasons = (*diagnostics.compromise_reasons, constraint_reason)
            winner_tags.append("constraint_compromise")
            ranked[0] = OutfitCandidate(
                item_ids=winner.item_ids,
                score=winner.score,
                rationale_tags=tuple(winner_tags),
            )
        elif compromise_reasons:
            ranked[0] = OutfitCandidate(
                item_ids=winner.item_ids,
                score=winner.score,
                rationale_tags=tuple(winner_tags),
            )
        return ranked[:3]

    def _enumerate_structural_combinations(
        self,
        *,
        buckets: dict[str, list[WardrobeItemContext]],
        require_footwear: bool,
    ) -> list[tuple[WardrobeItemContext, ...]]:
        """Build every structurally wearable combination from ranked bucket items."""
        combinations: list[tuple[WardrobeItemContext, ...]] = []
        seen: set[tuple[UUID, ...]] = set()

        def _add(pieces: tuple[WardrobeItemContext, ...]) -> None:
            key = tuple(item.id for item in pieces)
            if key in seen:
                return
            valid, _ = validate_outfit_structure(pieces, require_footwear=require_footwear)
            if not valid:
                return
            seen.add(key)
            combinations.append(pieces)

        dresses = buckets.get("dress", [])[: self._TOP_K_PER_BUCKET]
        tops = buckets.get("top", [])[: self._TOP_K_PER_BUCKET]
        bottoms = buckets.get("bottom", [])[: self._TOP_K_PER_BUCKET]
        shoes = buckets.get("shoe", [])[: self._TOP_K_PER_BUCKET]
        outers = buckets.get("outer", [])[: self._MAX_OUTER_VARIANTS]

        for dress in dresses:
            if not require_footwear:
                _add((dress,))
            for shoe in shoes:
                _add((dress, shoe))
                for outer in outers:
                    _add((dress, shoe, outer))

        if tops and bottoms:
            for top, bottom in itertools.product(tops, bottoms):
                if not require_footwear:
                    _add((top, bottom))
                for shoe in shoes:
                    _add((top, bottom, shoe))
                    for outer in outers:
                        _add((top, bottom, shoe, outer))

        for base in list(combinations):
            self._extend_combination_with_optionals(
                base,
                buckets=buckets,
                add_combination=_add,
            )

        return combinations

    def _extend_candidates_with_optional_buckets(
        self,
        candidates: list[OutfitCandidate],
        *,
        buckets: dict[str, list[WardrobeItemContext]],
        items_by_id: dict[UUID, WardrobeItemContext],
        scoring_context: OutfitScoringContext,
        diversity_context: DiversityContext,
        diversity_meta: dict[tuple[UUID, ...], tuple[float, float]],
        diagnostics: OutfitEngineDiagnostics,
    ) -> list[OutfitCandidate]:
        """Try adding one item from each optional bucket to accepted core candidates."""
        if not candidates:
            return candidates
        extended = list(candidates)
        seen = {candidate.item_ids for candidate in candidates}
        for candidate in candidates:
            pieces = tuple(
                items_by_id[item_id]
                for item_id in candidate.item_ids
                if item_id in items_by_id
            )
            if not pieces:
                continue
            present_buckets = {
                engine_bucket(item.category, item.name, metadata=item.fashion_metadata)
                for item in pieces
            }
            for optional_bucket in OPTIONAL_BUCKETS:
                if optional_bucket in present_buckets:
                    continue
                for optional_item in buckets.get(optional_bucket, [])[: self._TOP_K_OPTIONAL]:
                    new_candidate = self._evaluate_candidate(
                        (*pieces, optional_item),
                        scoring_context=scoring_context,
                        diversity_context=diversity_context,
                        diversity_meta=diversity_meta,
                        tags=(f"with_{optional_bucket}",),
                        diagnostics=diagnostics,
                    )
                    if new_candidate is not None and new_candidate.item_ids not in seen:
                        extended.append(new_candidate)
                        seen.add(new_candidate.item_ids)
        return extended

    @staticmethod
    def _extend_combination_with_optionals(
        base: tuple[WardrobeItemContext, ...],
        *,
        buckets: dict[str, list[WardrobeItemContext]],
        add_combination,
    ) -> None:
        """Add optional-bucket variants for one structurally valid base combination."""
        present_buckets = {
            engine_bucket(item.category, item.name, metadata=item.fashion_metadata)
            for item in base
        }
        for optional_bucket in OPTIONAL_BUCKETS:
            if optional_bucket in present_buckets:
                continue
            for optional_item in buckets.get(optional_bucket, [])[: RuleBasedOutfitCandidateEngine._TOP_K_OPTIONAL]:
                add_combination((*base, optional_item))

    @staticmethod
    def _best_fallback(
        items: list[WardrobeItemContext],
        *,
        scoring_context: OutfitScoringContext,
    ) -> tuple[WardrobeItemContext, ...] | None:
        """Pick the strongest small combination when templates produce nothing.

        Never returns multiple items from the same exclusive category.
        """
        by_bucket: dict[str, list[WardrobeItemContext]] = {}
        for item in items:
            by_bucket.setdefault(category_bucket(item.category, item.name), []).append(item)

        dress = by_bucket.get("dress", [])
        if dress:
            shoes = by_bucket.get("shoe", [])
            if shoes:
                return (dress[0], shoes[0])
            return (dress[0],)

        tops = by_bucket.get("top", [])
        bottoms = by_bucket.get("bottom", [])
        shoes = by_bucket.get("shoe", [])
        if tops and bottoms and shoes:
            return (tops[0], bottoms[0], shoes[0])
        if tops and bottoms:
            return (tops[0], bottoms[0])
        return None


def _bucket_item_rank(item: WardrobeItemContext, context: OutfitScoringContext) -> float:
    """Rank bucket items with exploration nudges for underused wardrobe pieces."""
    return score_item(item, context)


def _dedupe_candidates(candidates: list[OutfitCandidate]) -> list[OutfitCandidate]:
    unique: list[OutfitCandidate] = []
    seen: set[tuple[UUID, ...]] = set()
    for candidate in candidates:
        if candidate.item_ids in seen:
            continue
        seen.add(candidate.item_ids)
        unique.append(candidate)
    return unique


def _filter_structurally_valid_candidates(
    candidates: list[OutfitCandidate],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
    require_footwear: bool,
) -> list[OutfitCandidate]:
    valid_candidates: list[OutfitCandidate] = []
    for candidate in candidates:
        pieces = tuple(
            items_by_id[item_id]
            for item_id in candidate.item_ids
            if item_id in items_by_id
        )
        if len(pieces) != len(candidate.item_ids):
            continue
        valid, _ = validate_outfit_structure(pieces, require_footwear=require_footwear)
        if valid:
            valid_candidates.append(candidate)
    return valid_candidates


def _resolve_engine_items(
    wardrobe_context: WardrobeContext,
    wardrobe_index: WardrobeIndex | None,
) -> list[WardrobeItemContext]:
    """Return the garment set the outfit engine should search."""
    if wardrobe_index is not None:
        return wardrobe_index.all_items()
    return _unique_items(wardrobe_context)


def _unique_items(wardrobe_context: WardrobeContext) -> list[WardrobeItemContext]:
    seen: set[UUID] = set()
    items: list[WardrobeItemContext] = []
    for collection in (
        wardrobe_context.favorite_items,
        wardrobe_context.recently_added,
        wardrobe_context.wardrobe_items,
    ):
        for item in collection:
            if item.id in seen:
                continue
            seen.add(item.id)
            items.append(item)
    return items
