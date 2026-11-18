"""Retry detection and session persistence for failed outfit generation."""

from __future__ import annotations

import re
from typing import Any

from app.ai.recommendation.outfit_readiness import OutfitReadinessEvaluator
from app.ai.recommendation.outfit_request_state import (
    OutfitRequestState,
    OutfitRequestStateMachine,
)
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, WardrobeContext

SESSION_KEY = "pending_outfit_retry"

_OUTFIT_RETRY_PATTERN = re.compile(
    r"^(?:"
    r"(?:please\s+)?try\s+again|"
    r"retry|"
    r"again|"
    r"one\s+more\s+time|"
    r"give\s+it\s+another\s+(?:try|go)|"
    r"can\s+you\s+try\s+again"
    r")(?:[.!?,\s]+|$)",
    re.I,
)


def is_outfit_retry_message(message: str) -> bool:
    """Return True when the user is asking Adèle to retry outfit generation."""
    normalized = message.strip()
    if not normalized:
        return False
    return bool(_OUTFIT_RETRY_PATTERN.match(normalized))


def outfit_state_to_session_payload(state: OutfitRequestState) -> dict[str, Any]:
    """Serialize accumulated outfit context for session storage."""
    return {
        "ready_to_generate": True,
        "occasion": state.occasion,
        "participant_role": state.participant_role,
        "dress_code": state.dress_code,
        "style": state.style,
        "season": state.season,
        "creativity_level": state.creativity_level,
        "constraints": list(state.constraints),
        "footwear_preference": state.footwear_preference,
    }


def build_pending_outfit_retry(
    *,
    message: str,
    payload: MessageCreateRequest,
    history: list[ConversationHistoryEntry],
    wardrobe_context: WardrobeContext,
) -> dict[str, Any] | None:
    """Build session payload when an outfit request fails after context was collected."""
    outfit_state = OutfitRequestStateMachine.apply_current_message(
        OutfitRequestStateMachine.build_from_history(history),
        message,
    )
    if not outfit_state.active:
        return None

    readiness = OutfitReadinessEvaluator().evaluate(
        message=message,
        payload=payload,
        wardrobe_context=wardrobe_context,
    )
    if not readiness.is_ready:
        return None

    merged = OutfitRequestState(
        active=True,
        occasion=readiness.occasion or outfit_state.occasion,
        style=readiness.style or outfit_state.style,
        season=readiness.season or outfit_state.season,
        creativity_level=readiness.creativity_level or outfit_state.creativity_level,
        footwear_preference=outfit_state.footwear_preference,
        constraints=outfit_state.constraints,
    )
    return outfit_state_to_session_payload(merged)


def apply_session_retry_to_payload(
    payload: MessageCreateRequest,
    session_state: dict[str, Any] | None,
) -> MessageCreateRequest:
    """Restore collected outfit fields when the user retries after a failure."""
    if session_state is None or not is_outfit_retry_message(payload.content):
        return payload

    pending = session_state.get(SESSION_KEY)
    if not isinstance(pending, dict) or not pending.get("ready_to_generate"):
        return payload

    updates: dict[str, Any] = {}
    if pending.get("occasion") and not payload.requested_occasion:
        updates["requested_occasion"] = pending["occasion"]
    if pending.get("style") and not payload.requested_style:
        updates["requested_style"] = pending["style"]
    if pending.get("season") and not payload.requested_season:
        updates["requested_season"] = pending["season"]
    if pending.get("creativity_level") is not None and payload.creativity_level is None:
        updates["creativity_level"] = pending["creativity_level"]
    if not updates:
        return payload
    return payload.model_copy(update=updates)


SESSION_KEY = "pending_outfit_retry"
CONSULTATION_SESSION_KEY = "outfit_consultation"


def outfit_consultation_to_session_payload(state: OutfitRequestState) -> dict[str, Any]:
    """Serialize in-progress consultation context for session storage."""
    return {
        "active": state.active,
        "vague_request": state.vague_request,
        "occasion": state.occasion,
        "participant_role": state.participant_role,
        "dress_code": state.dress_code,
        "style": state.style,
        "season": state.season,
        "creativity_level": state.creativity_level,
        "constraints": list(state.constraints),
        "footwear_preference": state.footwear_preference,
        "pending_field": state.pending_field,
    }


def persist_outfit_consultation(
    session_state: dict[str, Any] | None,
    state: OutfitRequestState,
) -> dict[str, Any]:
    """Store consultation progress so it survives long conversations."""
    updated = dict(session_state or {})
    if not state.active:
        updated.pop(CONSULTATION_SESSION_KEY, None)
        return updated or {}
    updated[CONSULTATION_SESSION_KEY] = outfit_consultation_to_session_payload(state)
    return updated


def merge_outfit_state_with_session(
    state: OutfitRequestState,
    session_state: dict[str, Any] | None,
) -> OutfitRequestState:
    """Restore persisted outfit context when history alone is incomplete."""
    from dataclasses import replace

    consultation = (session_state or {}).get(CONSULTATION_SESSION_KEY)
    pending = (session_state or {}).get(SESSION_KEY)
    session_payload: dict[str, Any] | None = None
    if isinstance(consultation, dict) and consultation.get("active"):
        session_payload = consultation
    elif isinstance(pending, dict) and pending.get("ready_to_generate"):
        session_payload = pending

    if session_payload is None:
        return state

    constraints = tuple(
        dict.fromkeys(
            (
                *state.constraints,
                *tuple(str(value) for value in (session_payload.get("constraints") or [])),
            )
        )
    )
    return replace(
        state,
        active=True,
        vague_request=state.vague_request or bool(session_payload.get("vague_request")),
        occasion=state.occasion or session_payload.get("occasion"),
        participant_role=state.participant_role or session_payload.get("participant_role"),
        dress_code=state.dress_code or session_payload.get("dress_code"),
        style=state.style or session_payload.get("style"),
        season=state.season or session_payload.get("season"),
        creativity_level=state.creativity_level or session_payload.get("creativity_level"),
        footwear_preference=state.footwear_preference or session_payload.get("footwear_preference"),
        constraints=constraints,
        pending_field=state.pending_field or session_payload.get("pending_field"),
    )


def clear_outfit_retry_state(session_state: dict[str, Any] | None) -> dict[str, Any] | None:
    """Remove pending outfit retry metadata after a successful generation."""
    if not session_state:
        return session_state
    updated = dict(session_state)
    updated.pop(SESSION_KEY, None)
    updated.pop(CONSULTATION_SESSION_KEY, None)
    return updated or None


__all__ = [
    "CONSULTATION_SESSION_KEY",
    "SESSION_KEY",
    "apply_session_retry_to_payload",
    "build_pending_outfit_retry",
    "clear_outfit_retry_state",
    "is_outfit_retry_message",
    "merge_outfit_state_with_session",
    "outfit_consultation_to_session_payload",
    "outfit_state_to_session_payload",
    "persist_outfit_consultation",
]
