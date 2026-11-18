"""Validate requested outfit mutations against actual selected item IDs."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.ai.recommendation.active_outfit_state import ActiveOutfitState


@dataclass(frozen=True)
class OutfitDeltaValidation:
    """Deterministic audit of an outfit mutation request."""

    operation: str
    requested_slots: tuple[str, ...]
    before_item_ids: tuple[UUID, ...]
    after_item_ids: tuple[UUID, ...]
    changed_item_ids: tuple[UUID, ...]
    added_item_ids: tuple[UUID, ...]
    removed_item_ids: tuple[UUID, ...]
    validation_passed: bool
    failure_reason: str | None = None


def validate_slot_mutation(
    *,
    before: ActiveOutfitState,
    after: ActiveOutfitState,
    requested_slots: tuple[str, ...],
    replace_existing: bool,
    remove_existing: bool = False,
    wardrobe_gap: bool = False,
) -> OutfitDeltaValidation:
    """Ensure explicit slot operations changed exactly what success copy claims."""
    before_ids = before.item_ids
    after_ids = after.item_ids
    before_set = set(before_ids)
    after_set = set(after_ids)
    changed = tuple(item_id for item_id in after_ids if item_id not in before_set)
    added = tuple(item_id for item_id in after_ids if item_id not in before_set)
    removed = tuple(item_id for item_id in before_ids if item_id not in after_set)

    if wardrobe_gap:
        return OutfitDeltaValidation(
            operation=_operation(replace_existing=replace_existing, remove_existing=remove_existing),
            requested_slots=requested_slots,
            before_item_ids=before_ids,
            after_item_ids=after_ids,
            changed_item_ids=changed,
            added_item_ids=added,
            removed_item_ids=removed,
            validation_passed=False,
            failure_reason="wardrobe_gap",
        )

    for slot in requested_slots:
        before_item = before.selected_items.get(slot)
        after_item = after.selected_items.get(slot)
        if remove_existing:
            if before_item is None and after_item is None:
                return _failed(
                    before=before,
                    after=after,
                    requested_slots=requested_slots,
                    replace_existing=replace_existing,
                    remove_existing=remove_existing,
                    reason=f"slot_absent:{slot}",
                )
            if before_item is not None and before_item in after.item_ids:
                return _failed(
                    before=before,
                    after=after,
                    requested_slots=requested_slots,
                    replace_existing=replace_existing,
                    remove_existing=remove_existing,
                    reason=f"slot_not_removed:{slot}",
                )
            if before_item is None and after_item is not None:
                return _failed(
                    before=before,
                    after=after,
                    requested_slots=requested_slots,
                    replace_existing=replace_existing,
                    remove_existing=remove_existing,
                    reason=f"slot_added_during_remove:{slot}",
                )
            continue
        if replace_existing or before_item is not None:
            if before_item is None:
                if after_item is None:
                    return _failed(
                        before=before,
                        after=after,
                        requested_slots=requested_slots,
                        replace_existing=replace_existing,
                        remove_existing=remove_existing,
                        reason=f"missing_added_slot:{slot}",
                    )
                continue
            if after_item is None:
                return _failed(
                    before=before,
                    after=after,
                    requested_slots=requested_slots,
                    replace_existing=replace_existing,
                    remove_existing=remove_existing,
                    reason=f"removed_instead_of_replaced:{slot}",
                )
            if before_item == after_item:
                return _failed(
                    before=before,
                    after=after,
                    requested_slots=requested_slots,
                    replace_existing=replace_existing,
                    remove_existing=remove_existing,
                    reason=f"slot_unchanged:{slot}",
                )
        else:
            if after_item is None:
                return _failed(
                    before=before,
                    after=after,
                    requested_slots=requested_slots,
                    replace_existing=replace_existing,
                    remove_existing=remove_existing,
                    reason=f"missing_added_slot:{slot}",
                )

    return OutfitDeltaValidation(
        operation=_operation(replace_existing=replace_existing, remove_existing=remove_existing),
        requested_slots=requested_slots,
        before_item_ids=before_ids,
        after_item_ids=after_ids,
        changed_item_ids=changed,
        added_item_ids=added,
        removed_item_ids=removed,
        validation_passed=True,
    )


def _failed(
    *,
    before: ActiveOutfitState,
    after: ActiveOutfitState,
    requested_slots: tuple[str, ...],
    replace_existing: bool,
    remove_existing: bool,
    reason: str,
) -> OutfitDeltaValidation:
    before_ids = before.item_ids
    after_ids = after.item_ids
    before_set = set(before_ids)
    after_set = set(after_ids)
    return OutfitDeltaValidation(
        operation=_operation(replace_existing=replace_existing, remove_existing=remove_existing),
        requested_slots=requested_slots,
        before_item_ids=before_ids,
        after_item_ids=after_ids,
        changed_item_ids=tuple(item_id for item_id in after_ids if item_id not in before_set),
        added_item_ids=tuple(item_id for item_id in after_ids if item_id not in before_set),
        removed_item_ids=tuple(item_id for item_id in before_ids if item_id not in after_set),
        validation_passed=False,
        failure_reason=reason,
    )


def _operation(*, replace_existing: bool, remove_existing: bool) -> str:
    if remove_existing:
        return "remove"
    return "replace" if replace_existing else "add"
