"""Structured active outfit state persisted across conversation turns."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any
from uuid import UUID

from app.ai.recommendation.outfit_refinement import last_generated_outfit_item_ids
from app.ai.recommendation.engine_buckets import engine_bucket, slot_for_bucket
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeItemContext

ACTIVE_OUTFIT_SESSION_KEY = "active_outfit"

CORE_SLOTS = frozenset({"top", "bottom", "dress", "jumpsuit"})
ACCESSORY_SLOTS = frozenset(
    {
        "shoes",
        "outerwear",
        "layering",
        "bag",
        "belt",
        "jewelry",
        "scarf",
        "hat",
        "watch",
        "sunglasses",
        "accessory",
    }
)
ALL_SLOTS = CORE_SLOTS | ACCESSORY_SLOTS | frozenset({"primary"})
OPTIONAL_SLOT_DEFAULTS = ("bag", "outerwear", "jewelry", "scarf")


@dataclass(frozen=True)
class SlotStatus:
    """Lifecycle state for one outfit slot."""

    slot: str
    status: str
    item_id: UUID | None = None


def slot_for_category(category: str, name: str | None = None, metadata: object | None = None) -> str:
    """Map a wardrobe category to an outfit slot."""
    bucket = engine_bucket(category, name, metadata=metadata)
    return slot_for_bucket(bucket, category=category)


@dataclass(frozen=True)
class ActiveOutfitState:
    """Explicit outfit composition tracked across refinement and completion turns."""

    goal: str = "complete_outfit"
    style: str | None = None
    occasion: str | None = None
    season: str | None = None
    selected_items: dict[str, UUID] = field(default_factory=dict)
    locked_slots: frozenset[str] = frozenset()
    rejected_item_ids: tuple[UUID, ...] = ()
    missing_required_slots: tuple[str, ...] = ()
    optional_slots: tuple[str, ...] = ("bag", "outerwear", "jewelry")
    extra_item_ids: tuple[UUID, ...] = ()

    @property
    def item_ids(self) -> tuple[UUID, ...]:
        return tuple(dict.fromkeys((*self.selected_items.values(), *self.extra_item_ids)))

    def slot_status_map(self) -> dict[str, SlotStatus]:
        """Return structured slot states for the active outfit."""
        from app.ai.recommendation.outfit_completeness import compute_missing_required_slots

        missing_required = set(compute_missing_required_slots(self.selected_items, goal=self.goal))
        rejected = set(self.rejected_item_ids)
        statuses: dict[str, SlotStatus] = {}

        for slot, item_id in self.selected_items.items():
            if item_id in rejected:
                statuses[slot] = SlotStatus(slot=slot, status="rejected", item_id=item_id)
            elif slot in self.locked_slots:
                statuses[slot] = SlotStatus(slot=slot, status="locked", item_id=item_id)
            else:
                statuses[slot] = SlotStatus(slot=slot, status="selected", item_id=item_id)

        for slot in missing_required:
            statuses[slot] = SlotStatus(slot=slot, status="missing")

        for slot in self.optional_slots:
            if slot in statuses:
                continue
            statuses[slot] = SlotStatus(slot=slot, status="optional")

        return statuses

    def with_style_context(
        self,
        *,
        style: str | None = None,
        occasion: str | None = None,
        season: str | None = None,
    ) -> ActiveOutfitState:
        updates: dict[str, object] = {}
        if style is not None:
            updates["style"] = style
        if occasion is not None:
            updates["occasion"] = occasion
        if season is not None:
            updates["season"] = season
        return replace(self, **updates) if updates else self

    def with_slot(self, slot: str, item_id: UUID, *, lock: bool = False) -> ActiveOutfitState:
        updated = dict(self.selected_items)
        previous_item_id = updated.get(slot)
        updated[slot] = item_id
        locked = set(self.locked_slots)
        if lock:
            locked.add(slot)
        from app.ai.recommendation.outfit_completeness import compute_missing_required_slots

        missing = compute_missing_required_slots(updated, goal=self.goal)
        # Drop the previous slot item and the newly selected item from extras so
        # replacements never produce duplicate categories via extra_item_ids.
        extras = tuple(
            extra_id
            for extra_id in self.extra_item_ids
            if extra_id not in {item_id, previous_item_id}
        )
        return replace(
            self,
            selected_items=updated,
            locked_slots=frozenset(locked),
            missing_required_slots=missing,
            extra_item_ids=extras,
        )

    def without_slot_duplicates(
        self,
        *,
        items_by_id: dict[UUID, WardrobeItemContext],
    ) -> ActiveOutfitState:
        """Ensure extras never reintroduce a category already present in selected slots."""
        selected_slots = set(self.selected_items)
        cleaned_extras: list[UUID] = []
        for extra_id in self.extra_item_ids:
            if extra_id in self.selected_items.values():
                continue
            item = items_by_id.get(extra_id)
            if item is None:
                cleaned_extras.append(extra_id)
                continue
            slot = slot_for_category(item.category, item.name, item.fashion_metadata)
            if slot in selected_slots:
                continue
            cleaned_extras.append(extra_id)
        if tuple(cleaned_extras) == self.extra_item_ids:
            return self
        return replace(self, extra_item_ids=tuple(cleaned_extras))

    def with_rejected(self, item_id: UUID) -> ActiveOutfitState:
        rejected = tuple(dict.fromkeys((*self.rejected_item_ids, item_id)))
        return replace(self, rejected_item_ids=rejected)

    def without_slot(
        self,
        slot: str,
        *,
        items_by_id: dict[UUID, WardrobeItemContext],
    ) -> ActiveOutfitState:
        """Remove a selected slot and any matching extras from the active outfit."""
        updated = dict(self.selected_items)
        removed_item_id = updated.pop(slot, None)
        locked = set(self.locked_slots)
        locked.discard(slot)
        rejected = self.rejected_item_ids
        if removed_item_id is not None:
            rejected = tuple(dict.fromkeys((*rejected, removed_item_id)))

        cleaned_extras: list[UUID] = []
        for extra_id in self.extra_item_ids:
            item = items_by_id.get(extra_id)
            if item is not None and slot_for_category(item.category, item.name, item.fashion_metadata) == slot:
                rejected = tuple(dict.fromkeys((*rejected, extra_id)))
                continue
            cleaned_extras.append(extra_id)

        from app.ai.recommendation.outfit_completeness import compute_missing_required_slots

        missing = compute_missing_required_slots(updated, goal=self.goal)
        return replace(
            self,
            selected_items=updated,
            locked_slots=frozenset(locked),
            rejected_item_ids=rejected,
            missing_required_slots=missing,
            extra_item_ids=tuple(cleaned_extras),
        )

    def to_session_payload(self) -> dict[str, Any]:
        return {
            "goal": self.goal,
            "style": self.style,
            "occasion": self.occasion,
            "season": self.season,
            "selected_items": {slot: str(item_id) for slot, item_id in self.selected_items.items()},
            "locked_slots": sorted(self.locked_slots),
            "rejected_item_ids": [str(item_id) for item_id in self.rejected_item_ids],
            "missing_required_slots": list(self.missing_required_slots),
            "optional_slots": list(self.optional_slots),
            "extra_item_ids": [str(item_id) for item_id in self.extra_item_ids],
        }

    @classmethod
    def from_session_payload(cls, payload: dict[str, Any]) -> ActiveOutfitState | None:
        selected_raw = payload.get("selected_items")
        if not isinstance(selected_raw, dict) or not selected_raw:
            return None
        selected: dict[str, UUID] = {}
        for slot, raw_id in selected_raw.items():
            try:
                selected[str(slot)] = UUID(str(raw_id))
            except ValueError:
                continue
        if not selected:
            return None
        rejected: tuple[UUID, ...] = ()
        raw_rejected = payload.get("rejected_item_ids")
        if isinstance(raw_rejected, list):
            parsed: list[UUID] = []
            for raw_id in raw_rejected:
                try:
                    parsed.append(UUID(str(raw_id)))
                except ValueError:
                    continue
            rejected = tuple(parsed)
        locked_raw = payload.get("locked_slots") or []
        locked = frozenset(str(value) for value in locked_raw if isinstance(value, str))
        missing_raw = payload.get("missing_required_slots") or []
        optional_raw = payload.get("optional_slots") or ["bag", "outerwear", "jewelry"]
        extra: tuple[UUID, ...] = ()
        raw_extra = payload.get("extra_item_ids")
        if isinstance(raw_extra, list):
            parsed_extra: list[UUID] = []
            for raw_id in raw_extra:
                try:
                    parsed_extra.append(UUID(str(raw_id)))
                except ValueError:
                    continue
            extra = tuple(parsed_extra)
        return cls(
            goal=str(payload.get("goal") or "complete_outfit"),
            style=payload.get("style"),
            occasion=payload.get("occasion"),
            season=payload.get("season"),
            selected_items=selected,
            locked_slots=locked,
            rejected_item_ids=rejected,
            missing_required_slots=tuple(str(value) for value in missing_raw),
            optional_slots=tuple(str(value) for value in optional_raw),
            extra_item_ids=extra,
        )


def build_active_outfit_from_items(
    item_ids: tuple[UUID, ...],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
    style: str | None = None,
    occasion: str | None = None,
    season: str | None = None,
    goal: str = "complete_outfit",
) -> ActiveOutfitState:
    """Build slot assignments from a flat list of wardrobe item IDs."""
    selected: dict[str, UUID] = {}
    extra: list[UUID] = []
    for item_id in item_ids:
        item = items_by_id.get(item_id)
        if item is None:
            extra.append(item_id)
            continue
        slot = slot_for_category(item.category, item.name, item.fashion_metadata)
        if slot in selected:
            # Never keep two items for the same category/slot.
            if slot in CORE_SLOTS:
                continue
            # Accessories: keep the latest assignment only.
            selected[slot] = item_id
            continue
        selected[slot] = item_id
    from app.ai.recommendation.outfit_completeness import compute_missing_required_slots

    missing = compute_missing_required_slots(selected, goal=goal)
    locked = frozenset(slot for slot in selected if slot in CORE_SLOTS)
    return ActiveOutfitState(
        goal=goal,
        style=style,
        occasion=occasion,
        season=season,
        selected_items=selected,
        locked_slots=locked,
        missing_required_slots=missing,
        extra_item_ids=tuple(dict.fromkeys(extra)),
    )


def restore_active_outfit(
    *,
    session_state: dict[str, Any] | None,
    history: list[ConversationHistoryEntry],
    wardrobe_items: list[WardrobeItemContext],
) -> ActiveOutfitState | None:
    """Restore active outfit from session state or the latest generated look."""
    payload = (session_state or {}).get(ACTIVE_OUTFIT_SESSION_KEY)
    if isinstance(payload, dict):
        restored = ActiveOutfitState.from_session_payload(payload)
        if restored is not None:
            return restored

    item_ids = last_generated_outfit_item_ids(history)
    if not item_ids:
        return None
    items_by_id = {item.id: item for item in wardrobe_items}
    return build_active_outfit_from_items(item_ids, items_by_id=items_by_id)


def enforce_one_item_per_slot(
    item_ids: tuple[UUID, ...],
    *,
    items_by_id: dict[UUID, WardrobeItemContext],
) -> tuple[UUID, ...]:
    """Keep at most one item per outfit slot, preserving first-seen order for cores."""
    selected: dict[str, UUID] = {}
    ordered: list[UUID] = []
    for item_id in item_ids:
        item = items_by_id.get(item_id)
        if item is None:
            if item_id not in ordered:
                ordered.append(item_id)
            continue
        slot = slot_for_category(item.category, item.name, item.fashion_metadata)
        if slot in selected:
            # Replace previous assignment for this slot.
            previous = selected[slot]
            if previous in ordered:
                ordered[ordered.index(previous)] = item_id
            selected[slot] = item_id
            continue
        selected[slot] = item_id
        ordered.append(item_id)
    return tuple(dict.fromkeys(ordered))


def persist_active_outfit(
    session_state: dict[str, Any] | None,
    active_outfit: ActiveOutfitState,
) -> dict[str, Any]:
    """Merge active outfit state into the conversation session payload."""
    updated = dict(session_state or {})
    updated[ACTIVE_OUTFIT_SESSION_KEY] = active_outfit.to_session_payload()
    return updated


def clear_active_outfit(session_state: dict[str, Any] | None) -> dict[str, Any] | None:
    """Remove active outfit metadata when starting a fresh look."""
    if not session_state or ACTIVE_OUTFIT_SESSION_KEY not in session_state:
        return session_state
    updated = dict(session_state)
    updated.pop(ACTIVE_OUTFIT_SESSION_KEY, None)
    return updated or None


__all__ = [
    "ACTIVE_OUTFIT_SESSION_KEY",
    "ActiveOutfitState",
    "ALL_SLOTS",
    "OPTIONAL_SLOT_DEFAULTS",
    "SlotStatus",
    "build_active_outfit_from_items",
    "clear_active_outfit",
    "enforce_one_item_per_slot",
    "persist_active_outfit",
    "restore_active_outfit",
    "slot_for_category",
]
