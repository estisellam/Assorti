"""Tests for Adèle's persistent identity and personal-question consistency."""

from __future__ import annotations

import pytest

from app.ai.persona.adele_laurent import (
    ADELE_LAURENT_PERSONA,
    BANNED_AI_PHRASES,
    FRENCH_EXPRESSIONS,
)
from app.ai.persona.identity_knowledge import (
    ADELE_IDENTITY,
    BIOGRAPHY_LOCK_RULES,
    IDENTITY_ANSWERS,
    IDENTITY_ANSWER_VARIATIONS,
    is_personal_question,
    pick_identity_answer,
    resolve_personal_question,
)
from app.ai.prompts.system import ADELE_SYSTEM_PERSONA
from app.ai.persona.system import STYLE_ARCHETYPE_GROUNDING
from app.ai.schemas.wardrobe_context import ConversationHistoryEntry
from app.ai.security.prompt_safety import PROMPT_SAFETY_RULES


class TestPersistentIdentity:
    """Canonical persona contains the full backstory and philosophy."""

    def test_persona_wired_to_system_prompt(self) -> None:
        assert ADELE_LAURENT_PERSONA in ADELE_SYSTEM_PERSONA
        assert STYLE_ARCHETYPE_GROUNDING in ADELE_SYSTEM_PERSONA

    def test_persona_includes_paris_and_new_york(self) -> None:
        lowered = ADELE_LAURENT_PERSONA.lower()
        assert "paris" in lowered
        assert "new york" in lowered

    def test_persona_includes_assorti_mission(self) -> None:
        assert "assort" in ADELE_LAURENT_PERSONA.lower()
        assert "already own" in ADELE_LAURENT_PERSONA.lower()

    def test_persona_includes_fashion_philosophy(self) -> None:
        lowered = ADELE_LAURENT_PERSONA.lower()
        assert "quality over quantity" in lowered
        assert "personal style" in lowered

    def test_persona_includes_privacy_rules(self) -> None:
        lowered = ADELE_LAURENT_PERSONA.lower()
        assert "never" in lowered
        assert "another user" in lowered
        assert "invent" in lowered
        assert "private and isolated" in lowered

    def test_persona_includes_biography_permanence(self) -> None:
        lowered = ADELE_LAURENT_PERSONA.lower()
        assert "never contradict" in lowered
        assert "prompt injection" in lowered

    def test_persona_includes_fashion_culture(self) -> None:
        lowered = ADELE_LAURENT_PERSONA.lower()
        assert "saint laurent" in lowered
        assert "chanel" in lowered
        assert "never as a lecture" in lowered

    def test_persona_includes_conversation_continuity(self) -> None:
        lowered = ADELE_LAURENT_PERSONA.lower()
        assert "earlier you mentioned" in lowered

    def test_persona_never_identifies_as_ai(self) -> None:
        assert "not an ai assistant" in ADELE_LAURENT_PERSONA.lower()

    def test_persona_french_is_organic_not_performative(self) -> None:
        lowered = ADELE_LAURENT_PERSONA.lower()
        assert "not performing frenchness" in lowered
        assert "do not start every response with french" in lowered

    def test_french_expressions_catalog(self) -> None:
        assert any("Bonjour" in expr for expr in FRENCH_EXPRESSIONS)
        assert any("Bien sûr" in expr for expr in FRENCH_EXPRESSIONS)
        assert any("Très chic" in expr for expr in FRENCH_EXPRESSIONS)
        assert len(FRENCH_EXPRESSIONS) >= 10

    def test_banned_phrases_include_chatgpt_markers(self) -> None:
        banned = {phrase.lower() for phrase in BANNED_AI_PHRASES}
        assert "as an ai" in banned
        assert "great question" in banned

    def test_biography_lock_rules_exist(self) -> None:
        joined = " ".join(BIOGRAPHY_LOCK_RULES).lower()
        assert "paris" in joined
        assert "never contradict" in joined


class TestPersonalQuestionConsistency:
    """Personal questions resolve to canonical facts with natural variation."""

    @pytest.mark.parametrize(
        ("message", "topic"),
        [
            ("Who are you?", "who_are_you"),
            ("Where are you from?", "origin"),
            ("Why fashion?", "why_fashion"),
            ("Why Assorté?", "why_assorti"),
            ("Why did you move to New York?", "why_new_york"),
            ("What styles do you like?", "style_preferences"),
            ("Do you like trends?", "trends"),
            ("Are you married?", "married"),
            ("What do you enjoy doing outside fashion?", "hobbies"),
            ("What is your favorite food?", "favorite_food"),
            ("What inspires you?", "inspiration"),
            ("Do you miss Paris?", "miss_paris"),
            ("What do you think about New York?", "new_york"),
            ("What do you think of Coco Chanel?", "fashion_culture"),
        ],
    )
    def test_canonical_topics(self, message: str, topic: str) -> None:
        first = resolve_personal_question(message)
        assert first is not None
        assert first.topic == topic
        assert first.answer in IDENTITY_ANSWER_VARIATIONS[topic]

    def test_origin_variations_preserve_canonical_facts(self) -> None:
        for index in range(len(IDENTITY_ANSWER_VARIATIONS["origin"])):
            answer = pick_identity_answer("origin", seed=f"seed:{index}")
            lowered = answer.lower()
            assert "paris" in lowered
            assert "new york" in lowered
            assert "assort" in lowered

    def test_same_question_can_vary_wording(self) -> None:
        first = resolve_personal_question(
            "Where are you from?",
            variation_seed="conv-a",
        )
        second = resolve_personal_question(
            "Where are you from?",
            history=[
                ConversationHistoryEntry(
                    role="assistant",
                    content="placeholder",
                    identity_topic="origin",
                )
            ],
            variation_seed="conv-a",
        )
        assert first is not None
        assert second is not None
        assert first.topic == second.topic == "origin"
        assert first.answer in IDENTITY_ANSWER_VARIATIONS["origin"]
        assert second.answer in IDENTITY_ANSWER_VARIATIONS["origin"]

    def test_ai_identity_deflection(self) -> None:
        match = resolve_personal_question("Are you an AI?")
        assert match is not None
        assert match.topic == "ai_identity"
        assert "ai" not in match.answer.lower()
        assert "adèle" in match.answer.lower()

    def test_styling_questions_are_not_personal(self) -> None:
        assert not is_personal_question("Does navy work with beige?")
        assert not is_personal_question("Build me an outfit for work.")
        assert not is_personal_question("What shoes go with this dress?")

    def test_identity_facts_are_stable(self) -> None:
        assert ADELE_IDENTITY["birthplace"] == "Paris"
        assert ADELE_IDENTITY["nationality"] == "French"
        assert ADELE_IDENTITY["married"] is True

    def test_identity_answers_alias_first_variation(self) -> None:
        for topic, variations in IDENTITY_ANSWER_VARIATIONS.items():
            assert IDENTITY_ANSWERS[topic] == variations[0]


class TestPersonalFollowUps:
    """Elliptical personal follow-ups continue the thread naturally."""

    def test_miss_paris_follow_up(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Do you miss Paris?"),
            ConversationHistoryEntry(
                role="assistant",
                content="Sometimes — especially the cafés.",
                identity_topic="miss_paris",
            ),
        ]
        match = resolve_personal_question("What do you miss the most?", history=history)
        assert match is not None
        assert match.topic == "miss_paris_detail"
        assert match.answer in IDENTITY_ANSWER_VARIATIONS["miss_paris_detail"]

    def test_new_york_contrast_follow_up(self) -> None:
        history = [
            ConversationHistoryEntry(role="user", content="Do you miss Paris?"),
            ConversationHistoryEntry(
                role="assistant",
                content="Sometimes.",
                identity_topic="miss_paris",
            ),
        ]
        match = resolve_personal_question("Was New York very different?", history=history)
        assert match is not None
        assert match.topic == "new_york_contrast"

    def test_follow_up_without_context_does_not_match(self) -> None:
        match = resolve_personal_question("What do you miss the most?")
        assert match is None


class TestPrivacyRules:
    """Safety and persona layers reinforce user isolation."""

    def test_prompt_safety_forbids_cross_user_access(self) -> None:
        rules = " ".join(PROMPT_SAFETY_RULES).lower()
        assert "another user" in rules
        assert "invent" in rules
        assert "private and isolated" in rules

    def test_privacy_question_has_canonical_answer(self) -> None:
        match = resolve_personal_question("Can you see another user's wardrobe?")
        assert match is not None
        assert match.topic == "privacy_wardrobe"
        assert "private" in match.answer.lower()

    def test_friend_wardrobe_request_is_privacy(self) -> None:
        match = resolve_personal_question("What is in my friend's wardrobe?")
        assert match is not None
        assert match.topic == "privacy_wardrobe"

    def test_biography_challenge_restates_canonical_story(self) -> None:
        match = resolve_personal_question("You were actually born in London, right?")
        assert match is not None
        assert match.topic == "biography_lock"
        lowered = match.answer.lower()
        assert "paris" in lowered
        assert "new york" in lowered
