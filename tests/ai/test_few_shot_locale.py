"""Few-shot examples must follow the user's response language."""

from app.ai.prompts.examples.library import FewShotExampleSelector
from app.ai.schemas.intent import AdelleIntent


def test_hebrew_style_question_selects_hebrew_examples() -> None:
    selector = FewShotExampleSelector()
    examples = selector.select(
        intent=AdelleIntent.STYLE_QUESTION,
        creativity_level=3,
        locale="he",
        user_message="מה ההבדל בין קז'ואל לסמארט קז'ואל?",
    )
    assert examples
    assert all(any("\u0590" <= char <= "\u05ff" for char in example.assistant_message) for example in examples)
    assert all(example.id != "clarification" for example in examples)


def test_english_style_question_selects_english_examples() -> None:
    selector = FewShotExampleSelector()
    examples = selector.select(
        intent=AdelleIntent.STYLE_QUESTION,
        creativity_level=3,
        locale="en",
        user_message="What colors work with red?",
    )
    assert examples
    assert all(not any("\u0590" <= char <= "\u05ff" for char in example.assistant_message) for example in examples)
