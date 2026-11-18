"""Cancellation is distinct from errors and aborts queued inference."""

from uuid import uuid4

from app.ai.cancellation import (
    RequestCancelledError,
    begin_request,
    cancel_conversation_request,
    checkpoint,
    current_cancellation,
    end_request,
)
from app.ai.rag.skip import should_skip_rag_retrieval
from app.ai.schemas.intent import AdelleIntent


def test_checkpoint_raises_after_cancel() -> None:
    conversation_id = uuid4()
    token = begin_request(conversation_id, "req-1")
    try:
        assert current_cancellation() is token
        cancel_conversation_request(conversation_id, "req-1")
        try:
            checkpoint("rag_retrieval")
            raise AssertionError("expected cancel")
        except RequestCancelledError as exc:
            assert exc.stage == "rag_retrieval"
    finally:
        end_request(token)


def test_superseded_request_is_cancelled() -> None:
    conversation_id = uuid4()
    first = begin_request(conversation_id, "old")
    second = begin_request(conversation_id, "new")
    try:
        assert first.is_cancelled()
        assert not second.is_cancelled()
        assert current_cancellation() is second
    finally:
        end_request(second)


def test_cancel_mismatched_request_id_does_not_stop_active() -> None:
    conversation_id = uuid4()
    token = begin_request(conversation_id, "req-keep")
    try:
        assert cancel_conversation_request(conversation_id, "other-id") is False
        assert token.is_cancelled() is False
    finally:
        end_request(token)


def test_outfit_intent_skips_generic_rag() -> None:
    assert should_skip_rag_retrieval(intent=AdelleIntent.OUTFIT_RECOMMENDATION) is True
    assert should_skip_rag_retrieval(intent=AdelleIntent.STYLE_QUESTION) is False
