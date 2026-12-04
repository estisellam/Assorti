from app.ai.prompts.registry import PromptRegistry
from app.ai.rag.schemas import style_question_collections, RagCollection
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import UserPreferencesContext, WardrobeContext, WardrobeSummary
from app.ai.services.prompt_builder import PromptBuildInput, PromptBuilder, bounded_style_num_ctx


def test_hebrew_style_question_keeps_product_english_next_to_question() -> None:
    request = PromptBuilder(PromptRegistry()).build_completion_request(
        PromptBuildInput(
            intent=AdelleIntent.STYLE_QUESTION,
            wardrobe_context=WardrobeContext(
                intent=AdelleIntent.STYLE_QUESTION,
                user_preferences=UserPreferencesContext(),
                wardrobe_summary=WardrobeSummary(),
            ),
            user_message="מה ההבדל בין קז'ואל לסמארט קז'ואל?",
            locale="he",
        )
    )
    assert "concise personal fashion stylist" in request.messages[0].content
    assert "Security and prompt safety rules" not in request.messages[0].content
    assert request.num_ctx == bounded_style_num_ctx(sum(len(m.content) for m in request.messages))
    user = request.messages[-1].content
    assert user.index("Output Language") < user.index("Question")
    assert "in English only" in user
    assert "עני בעברית" not in user


def test_style_num_ctx_never_uses_8192() -> None:
    assert bounded_style_num_ctx(500) == 2048
    assert bounded_style_num_ctx(3000) == 2048
    assert bounded_style_num_ctx(6000) == 3072
    assert bounded_style_num_ctx(20000) == 4096
    assert bounded_style_num_ctx(20000) < 8192


def test_style_rag_collections_are_question_specific() -> None:
    assert style_question_collections("איזה צבעים מתאימים לאדום?") == (RagCollection.COLOR_HARMONY,)
    assert RagCollection.DRESS_CODES in style_question_collections("מה ההבדל בין קז'ואל לסמארט קז'ואל?")
    assert RagCollection.OUTFIT_RULES in style_question_collections("האם נעלי ספורט מתאימות לשמלה?")


def test_style_question_prompt_includes_taste_not_ids() -> None:
    from uuid import uuid4

    from app.ai.preference_learning.schemas import PreferenceSignal, UserPreferenceProfile

    profile = UserPreferenceProfile(
        favorite_colors=[PreferenceSignal(value="navy", confidence=0.9)],
        frequently_selected_garment_ids=[PreferenceSignal(value=str(uuid4()), confidence=0.8)],
    )
    context = WardrobeContext(
        intent=AdelleIntent.STYLE_QUESTION,
        user_preferences=UserPreferencesContext(),
        wardrobe_summary=WardrobeSummary(),
        user_preference_profile=profile,
    )
    request = PromptBuilder(PromptRegistry()).build_completion_request(
        PromptBuildInput(
            intent=AdelleIntent.STYLE_QUESTION,
            wardrobe_context=context,
            user_message="איזה צבעים מתאימים לאדום?",
            locale="he",
        )
    )
    user = request.messages[-1].content
    assert "## Taste" in user
    assert "navy" in user
    assert "frequently_selected" not in user
    assert str(profile.frequently_selected_garment_ids[0].value) not in user
