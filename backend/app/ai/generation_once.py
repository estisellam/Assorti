"""Exactly-once Adèle generation for a (conversation, request_id) pair."""

from __future__ import annotations

import logging
import threading
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from uuid import UUID, uuid4

logger = logging.getLogger(__name__)

_CLAIM_TTL_SECONDS = 600.0
_WAIT_SECONDS = 400.0

_lock = threading.Lock()
_slots: dict[tuple[UUID, str], "GenerationSlot"] = {}
_erased_conversations: set[UUID] = set()
_current_claim: ContextVar[GenerationClaim | None] = ContextVar(
    "adelle_generation_claim",
    default=None,
)


@dataclass
class GenerationSlot:
    """Shared in-flight or completed generation for one client request_id."""

    execution_id: str
    event: threading.Event = field(default_factory=threading.Event)
    response: object | None = None
    created_at: float = field(default_factory=time.monotonic)


@dataclass(frozen=True)
class GenerationClaim:
    slot: GenerationSlot
    owner: bool
    request_id: str | None
    conversation_id: UUID


def reset_generation_slots() -> None:
    """Drop all claims. Test helper only."""
    with _lock:
        _slots.clear()


def acquire_generation(conversation_id: UUID, request_id: str | None) -> GenerationClaim:
    """Claim generation. Duplicate request_id joins the in-flight slot."""
    from app.core.exceptions import ConversationNotFoundError

    with _lock:
        if conversation_id in _erased_conversations:
            raise ConversationNotFoundError()
    execution_id = str(uuid4())
    if not request_id:
        slot = GenerationSlot(execution_id=execution_id)
        logger.info(
            "adelle_generation_begin request_id=none conversation_id=%s "
            "generation_execution_id=%s",
            conversation_id,
            execution_id,
        )
        return GenerationClaim(
            slot=slot,
            owner=True,
            request_id=None,
            conversation_id=conversation_id,
        )

    key = (conversation_id, request_id)
    now = time.monotonic()
    with _lock:
        if conversation_id in _erased_conversations:
            raise ConversationNotFoundError()
        _prune_locked(now)
        existing = _slots.get(key)
        if existing is not None:
            logger.info(
                "adelle_generation_duplicate request_id=%s conversation_id=%s "
                "generation_execution_id=%s",
                request_id,
                conversation_id,
                existing.execution_id,
            )
            return GenerationClaim(
                slot=existing,
                owner=False,
                request_id=request_id,
                conversation_id=conversation_id,
            )
        slot = GenerationSlot(execution_id=execution_id)
        _slots[key] = slot
        logger.info(
            "adelle_generation_begin request_id=%s conversation_id=%s "
            "generation_execution_id=%s",
            request_id,
            conversation_id,
            execution_id,
        )
        return GenerationClaim(
            slot=slot,
            owner=True,
            request_id=request_id,
            conversation_id=conversation_id,
        )


def publish_generation(claim: GenerationClaim, response: object) -> None:
    """Share the completed response with duplicate waiters."""
    with _lock:
        if claim.conversation_id in _erased_conversations:
            claim.slot.response = None
        else:
            claim.slot.response = response
        claim.slot.event.set()


def bind_current_claim(claim: GenerationClaim) -> object:
    """Bind this worker's generation claim for publish_current_generation."""
    return _current_claim.set(claim)


def publish_current_generation(response: object) -> None:
    """Publish if this worker owns the in-flight request_id."""
    claim = _current_claim.get()
    if claim is None or not claim.owner:
        return
    try:
        publish_generation(claim, response)
    finally:
        _current_claim.set(None)


def wait_for_generation(claim: GenerationClaim, *, timeout: float = _WAIT_SECONDS) -> object | None:
    """Block until the owner publishes, or timeout."""
    claim.slot.event.wait(timeout)
    with _lock:
        if claim.conversation_id in _erased_conversations:
            return None
        return claim.slot.response


def erase_conversation_generations(conversation_id: UUID) -> None:
    """Evict completed snapshots, wake waiters and reject delayed publication."""
    with _lock:
        _erased_conversations.add(conversation_id)
        for key in list(_slots):
            if key[0] == conversation_id:
                slot = _slots.pop(key)
                slot.response = None
                slot.event.set()


def _prune_locked(now: float) -> None:
    expired = [
        key
        for key, slot in _slots.items()
        if now - slot.created_at > _CLAIM_TTL_SECONDS
    ]
    for key in expired:
        _slots.pop(key, None)
