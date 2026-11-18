"""Penalize repetition and reward wardrobe exploration in outfit ranking."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

from app.ai.intelligence.color_utils import is_colorful_garment, is_neutral, normalize_colors
from app.ai.recommendation.metadata_resolver import resolve_garment_metadata
from app.ai.recommendation.outfit_validator import category_bucket
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext

_HISTORY_LIMIT = 8

_REPEAT_OUTFIT_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\brepeat (that|the|this|my) (look|outfit|combination)\b", re.I),
    re.compile(r"\bsame outfit\b", re.I),
    re.compile(r"\bwear (that|the|this) again\b", re.I),
    re.compile(r"\bprevious look\b", re.I),
    re.compile(r"\blast (look|outfit|recommendation)\b", re.I),
    re.compile(r"\bshow me (that|the) (look|outfit) again\b", re.I),
)


@dataclass(frozen=True)
class DiversityContext:
    """Recent styling signals used to discourage repetitive recommendations."""

    recent_outfit_signatures: tuple[frozenset[UUID], ...]
    garment_usage_counts: dict[UUID, int]
    recent_palettes: tuple[frozenset[str], ...]
    recent_footwear_ids: tuple[UUID, ...]
    recent_silhouette_families: tuple[str, ...]
    recent_dress_ids: tuple[UUID, ...]
    recent_statement_item_ids: tuple[UUID, ...]
    repeat_requested: bool = False


def wants_repeat_outfit(
    user_message: str | None = None,
    *,
    history: list[ConversationHistoryEntry] | None = None,
) -> bool:
    """Return True when the user explicitly asks to reuse a previous look."""
    if user_message and _message_wants_repeat(user_message):
        return True
    if history:
        for entry in reversed(history):
            if entry.role == "user" and _message_wants_repeat(entry.content):
                return True
    return False


def _message_wants_repeat(content: str) -> bool:
    text = content.strip()
    if not text:
        return False
    return any(pattern.search(text) for pattern in _REPEAT_OUTFIT_PATTERNS)


def build_diversity_context(
    history: list[ConversationHistoryEntry],
    *,
    items_by_id: dict[UUID, WardrobeItemContext] | None = None,
    limit: int = _HISTORY_LIMIT,
    repeat_requested: bool = False,
) -> DiversityContext:
    """Summarize conversation history for diversity-aware scoring."""
    signatures: list[frozenset[UUID]] = []
    garment_counts: dict[UUID, int] = {}
    palettes: list[frozenset[str]] = []
    footwear_ids: list[UUID] = []
    silhouettes: list[str] = []
    dress_ids: list[UUID] = []
    statement_ids: list[UUID] = []

    for entry in reversed(history):
        if not entry.outfit_generated or not entry.generated_outfit_item_ids:
            continue
        item_ids = frozenset(entry.generated_outfit_item_ids)
        signatures.append(item_ids)
        for item_id in item_ids:
            garment_counts[item_id] = garment_counts.get(item_id, 0) + 1
        if items_by_id:
            pieces = tuple(
                items_by_id[item_id]
                for item_id in entry.generated_outfit_item_ids
                if item_id in items_by_id
            )
            if pieces:
                silhouettes.append(silhouette_family(pieces))
                dress_id = _dress_item_id(pieces)
                if dress_id is not None:
                    dress_ids.append(dress_id)
                statement_id = statement_item_id(pieces)
                if statement_id is not None:
                    statement_ids.append(statement_id)
            palette_colors = [
                items_by_id[item_id].color
                for item_id in entry.generated_outfit_item_ids
                if item_id in items_by_id and items_by_id[item_id].color
            ]
            palette = frozenset(normalize_colors(palette_colors))
            if palette:
                palettes.append(palette)
            for item_id in entry.generated_outfit_item_ids:
                item = items_by_id.get(item_id)
                if item is not None and _is_footwear_category(item.category):
                    footwear_ids.append(item_id)
                    break
        if len(signatures) >= limit:
            break

    return DiversityContext(
        recent_outfit_signatures=tuple(reversed(signatures)),
        garment_usage_counts=garment_counts,
        recent_palettes=tuple(reversed(palettes)),
        recent_footwear_ids=tuple(reversed(footwear_ids)),
        recent_silhouette_families=tuple(reversed(silhouettes)),
        recent_dress_ids=tuple(reversed(dress_ids)),
        recent_statement_item_ids=tuple(reversed(statement_ids)),
        repeat_requested=repeat_requested,
    )


def extract_recent_outfit_signatures(
    history: list[ConversationHistoryEntry],
    *,
    limit: int = _HISTORY_LIMIT,
) -> tuple[frozenset[UUID], ...]:
    """Collect item-id sets from recent generated outfits in conversation history."""
    return build_diversity_context(history, limit=limit).recent_outfit_signatures


def silhouette_family(pieces: tuple[WardrobeItemContext, ...]) -> str:
    """Classify the outfit template shape for diversity tracking."""
    buckets = {category_bucket(item.category) for item in pieces}
    if "dress" in buckets and len(buckets) <= 3:
        if "outer" in buckets:
            return "dress_layered"
        return "dress_only"
    if "top" in buckets and "bottom" in buckets:
        if "outer" in buckets:
            return "top_bottom_layered"
        return "top_bottom"
    if len(pieces) == 2:
        return "two_piece"
    return "mixed"


def statement_item_id(pieces: tuple[WardrobeItemContext, ...]) -> UUID | None:
    """Return the boldest non-neutral garment in the outfit, if any."""
    best_id: UUID | None = None
    best_score = 0.0
    for item in pieces:
        metadata = resolve_garment_metadata(item)
        color = metadata.primary_color or item.color or ""
        if not color or is_neutral(color):
            continue
        score = 1.0
        if is_colorful_garment(color):
            score += 0.5
        if score > best_score:
            best_score = score
            best_id = item.id
    return best_id


def _dress_item_id(pieces: tuple[WardrobeItemContext, ...]) -> UUID | None:
    for item in pieces:
        if category_bucket(item.category) == "dress":
            return item.id
    return None


def diversity_penalty(
    item_ids: tuple[UUID, ...],
    recent_signatures: tuple[frozenset[UUID], ...],
) -> float:
    """Return a penalty when a candidate repeats a recent outfit."""
    if not recent_signatures:
        return 0.0
    candidate = frozenset(item_ids)
    penalty = 0.0
    for index, previous in enumerate(reversed(recent_signatures)):
        if previous == candidate:
            penalty += 8.0
            continue
        overlap = len(previous.intersection(candidate))
        if overlap == 0:
            continue
        ratio = overlap / max(len(previous), len(candidate))
        recency_weight = 1.0 + (index * 0.35)
        penalty += ratio * 3.5 * recency_weight
    return penalty


def garment_usage_penalty(
    item_ids: tuple[UUID, ...],
    usage_counts: dict[UUID, int],
) -> float:
    """Penalize candidates that lean on garments already shown in this conversation."""
    if not usage_counts:
        return 0.0
    penalty = 0.0
    for item_id in item_ids:
        usage = usage_counts.get(item_id, 0)
        if usage >= 3:
            penalty += 1.2 + (usage - 2) * 0.55
        elif usage == 2:
            penalty += 0.75
        elif usage == 1:
            penalty += 0.25
    return penalty


def exploration_bonus(
    item_ids: tuple[UUID, ...],
    usage_counts: dict[UUID, int],
) -> float:
    """Reward candidates that introduce fresh pieces from the wardrobe."""
    if not usage_counts:
        return 0.0
    bonus = 0.0
    for item_id in item_ids:
        if usage_counts.get(item_id, 0) == 0:
            bonus += 0.35
    return min(1.4, bonus)


def palette_repeat_penalty(
    colors: list[str],
    recent_palettes: tuple[frozenset[str], ...],
) -> float:
    """Penalize repeating the same dominant palette within a conversation."""
    normalized = frozenset(normalize_colors(colors))
    if not normalized or not recent_palettes:
        return 0.0
    penalty = 0.0
    for index, previous in enumerate(reversed(recent_palettes)):
        if previous == normalized:
            penalty += 2.5
            continue
        overlap = len(previous.intersection(normalized))
        if overlap == 0:
            continue
        ratio = overlap / max(len(previous), len(normalized))
        recency_weight = 1.0 + (index * 0.2)
        penalty += ratio * 1.5 * recency_weight
    return penalty


def footwear_repeat_penalty(
    pieces: tuple[WardrobeItemContext, ...],
    recent_footwear_ids: tuple[UUID, ...],
) -> float:
    """Discourage immediately reusing the same shoes from the last recommendation."""
    if not recent_footwear_ids:
        return 0.0
    last_shoe = recent_footwear_ids[-1]
    for item in pieces:
        if _is_footwear_category(item.category) and item.id == last_shoe:
            return 1.25
    return 0.0


def dress_repeat_penalty(
    pieces: tuple[WardrobeItemContext, ...],
    recent_dress_ids: tuple[UUID, ...],
) -> float:
    """Discourage reusing the same dress from recent recommendations."""
    dress_id = _dress_item_id(pieces)
    if dress_id is None or not recent_dress_ids:
        return 0.0
    if dress_id == recent_dress_ids[-1]:
        return 1.6
    if dress_id in recent_dress_ids[-3:]:
        return 0.85
    return 0.0


def silhouette_repeat_penalty(
    pieces: tuple[WardrobeItemContext, ...],
    recent_silhouettes: tuple[str, ...],
) -> float:
    """Penalize repeating the same outfit template shape."""
    if not recent_silhouettes:
        return 0.0
    family = silhouette_family(pieces)
    if family == recent_silhouettes[-1]:
        return 0.55
    if family in recent_silhouettes[-3:]:
        return 0.25
    return 0.0


def statement_repeat_penalty(
    pieces: tuple[WardrobeItemContext, ...],
    recent_statement_ids: tuple[UUID, ...],
) -> float:
    """Penalize reusing the same statement garment too often."""
    statement_id = statement_item_id(pieces)
    if statement_id is None or not recent_statement_ids:
        return 0.0
    if statement_id == recent_statement_ids[-1]:
        return 0.9
    if statement_id in recent_statement_ids[-3:]:
        return 0.45
    return 0.0


def _is_footwear_category(category: str) -> bool:
    lowered = category.lower()
    return any(token in lowered for token in ("shoe", "heel", "boot", "sneaker", "loafer", "sandal"))


def silhouette_novelty_bonus(
    pieces: tuple[WardrobeItemContext, ...],
    recent_signatures: tuple[frozenset[UUID], ...],
) -> float:
    """Reward a different garment count or template shape from recent outfits."""
    if not recent_signatures:
        return 0.0
    last = recent_signatures[-1]
    candidate_count = len(pieces)
    last_count = len(last)
    if candidate_count != last_count:
        return 0.35
    return 0.0


def compute_diversity_adjustment(
    pieces: tuple[WardrobeItemContext, ...],
    context: DiversityContext,
) -> tuple[float, float]:
    """Return (penalty, bonus) for one candidate outfit."""
    if context.repeat_requested:
        return 0.0, 0.0

    item_ids = tuple(item.id for item in pieces)
    colors = [
        resolve_garment_metadata(item).primary_color or item.color or ""
        for item in pieces
    ]
    penalty = (
        diversity_penalty(item_ids, context.recent_outfit_signatures)
        + garment_usage_penalty(item_ids, context.garment_usage_counts)
        + palette_repeat_penalty(colors, context.recent_palettes)
        + footwear_repeat_penalty(pieces, context.recent_footwear_ids)
        + dress_repeat_penalty(pieces, context.recent_dress_ids)
        + silhouette_repeat_penalty(pieces, context.recent_silhouette_families)
        + statement_repeat_penalty(pieces, context.recent_statement_item_ids)
    )
    bonus = exploration_bonus(item_ids, context.garment_usage_counts) + silhouette_novelty_bonus(
        pieces,
        context.recent_outfit_signatures,
    )
    return round(penalty, 3), round(bonus, 3)


def candidate_diversity_rank_key(
    *,
    score: float,
    penalty: float,
    bonus: float,
) -> tuple[float, float, float]:
    """Sort key that prefers quality first, then exploration when scores are close."""
    adjusted = score + bonus * 0.08 - penalty * 0.01
    return (round(adjusted, 3), round(bonus, 3), -round(penalty, 3))
