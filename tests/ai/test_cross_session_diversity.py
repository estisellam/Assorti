"""Looks from the past week in other chats still discourage repeats."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from app.ai.recommendation.outfit_diversity import build_diversity_context, diversity_penalty
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry, diversity_history


def _look(ids):
    return ConversationHistoryEntry(
        role="assistant", content="", outfit_generated=True, generated_outfit_item_ids=ids,
        created_at=datetime.now(timezone.utc) - timedelta(days=1),
    )


class _Ctx:
    def __init__(self, recent, current):
        self.recent_looks = recent
        self.conversation_history = current


def test_past_week_look_is_penalized_in_a_new_conversation():
    shirt, jeans, skirt = uuid4(), uuid4(), uuid4()
    ctx = _Ctx(recent=[_look([shirt, jeans])], current=[])
    diversity = build_diversity_context(diversity_history(ctx))
    assert diversity_penalty((shirt, jeans), diversity.recent_outfit_signatures) > 0
    assert diversity_penalty((skirt,), diversity.recent_outfit_signatures) == 0


def test_duplicate_of_current_conversation_is_not_counted_twice():
    a, b = uuid4(), uuid4()
    ctx = _Ctx(recent=[_look([a, b])], current=[_look([a, b])])
    assert len(diversity_history(ctx)) == 1


def test_recent_looks_come_before_current_history():
    a, b, c = uuid4(), uuid4(), uuid4()
    ctx = _Ctx(recent=[_look([a])], current=[_look([b, c])])
    assert diversity_history(ctx)[0].generated_outfit_item_ids == [a]
