"""English product policy and conservative classification; synthetic data only."""
from uuid import uuid4

import pytest

from app.ai.garment_analysis.analyzer import GarmentAnalyzer, _vision_request
from app.ai.recommendation.engine_buckets import CORE_BUCKETS, ENGINE_BUCKETS, engine_bucket
from app.ai.recommendation.thermal_semantics import item_thermal_burden
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.garment_metadata import snapshot_prediction, diff_prediction_fields
from app.ai.schemas.message import MessageCreateRequest
from app.ai.schemas.wardrobe_context import WardrobeItemContext
from app.ai.services.adelle_service import infer_response_locale
from app.ai.styling.garment_vocab import (
    COLOR_DETAILS, COLOR_DETAIL_FAMILIES, SUBTYPES, apply_bucket_field_rules,
    canonicalize_edit_tokens, display_name_en,
)


@pytest.mark.parametrize('locale', [None, 'he', 'he-IL', 'en', 'fr'])
def test_new_messages_use_english_without_changing_user_text(locale):
    text = 'בקשה עם שם פריט ישן'
    request = MessageCreateRequest(content=text, locale=locale)
    assert request.content == text
    assert request.locale == infer_response_locale(request) == 'en'


@pytest.mark.parametrize('subtype', ['socks', 'ankle_socks', 'crew_socks', 'knee_high_socks', 'tights', 'pantyhose', 'stockings', 'hosiery'])
def test_hosiery_cannot_become_a_core_bottom_or_shoe(subtype):
    metadata = GarmentAnalyzer._parse_payload({'bucket': 'bottom', 'subtype': subtype, 'color': 'black'})
    assert metadata.engine_bucket == 'other'
    assert metadata.subcategory == subtype
    assert metadata.engine_bucket in ENGINE_BUCKETS - CORE_BUCKETS
    assert engine_bucket('Bottoms', subtype, metadata) == 'other'
    assert apply_bucket_field_rules(metadata.model_dump())['subcategory'] == subtype


def test_observed_coat_bucket_response_recovers_exact_existing_subtype():
    metadata = GarmentAnalyzer._parse_payload({'scene': 'single_garment', 'bucket': 'coat', 'color': 'ivory'})
    assert (metadata.engine_bucket, metadata.subcategory) == ('outer', 'coat')
    assert GarmentAnalyzer._parse_payload({'bucket': 'unidentified object'}).engine_bucket is None


@pytest.mark.parametrize('shade,family', list(COLOR_DETAIL_FAMILIES.items()))
def test_shades_retain_engine_family_and_separate_detail(shade, family):
    metadata = GarmentAnalyzer._parse_payload({'bucket': 'top', 'subtype': 'shirt', 'color': shade})
    assert metadata.primary_color == family
    assert metadata.color_detail == shade
    assert metadata.material is None and metadata.sleeve_length is None
    edited = canonicalize_edit_tokens(metadata.model_dump())
    assert edited['primary_color'] == family and edited['color_detail'] in COLOR_DETAILS


def test_conflicting_shade_and_unsupported_attributes_are_not_invented():
    metadata = GarmentAnalyzer._parse_payload({'bucket': 'other', 'subtype': 'socks', 'color': 'red', 'color_detail': 'mint', 'secondary_colors': ['white', 'white', 'not_a_color']})
    cleaned = apply_bucket_field_rules(metadata.model_dump())
    assert cleaned['color_detail'] is None
    assert metadata.secondary_colors == ['white']
    assert metadata.material is None and metadata.fit is None
    assert canonicalize_edit_tokens({'engine_bucket': 'other', 'subcategory': 'gloves', 'length': 'knee_high'})['length'] is None


def test_specific_natural_name_does_not_claim_unseen_fiber_content():
    assert display_name_en(engine_bucket='dress', subtype='midi_dress', color='blue', color_detail='cobalt', pattern='stripe', material='cotton', length='midi') == 'Cobalt blue striped midi dress'
    assert display_name_en(engine_bucket='other', subtype='socks', color='gray', color_detail='charcoal', material=None, length=None) == 'Charcoal gray socks'


def test_thermal_rules_still_distinguish_outerwear_from_light_top():
    coat = WardrobeItemContext(id=uuid4(), name='Coat', category='Outerwear', fashion_metadata=GarmentFashionMetadata(engine_bucket='outer', subcategory='coat', material='wool'))
    top = WardrobeItemContext(id=uuid4(), name='T-shirt', category='Tops', fashion_metadata=GarmentFashionMetadata(engine_bucket='top', subcategory='t_shirt'))
    assert item_thermal_burden(coat) > item_thermal_burden(top)
    assert set(SUBTYPES) <= ENGINE_BUCKETS
    request = _vision_request()
    from app.config.settings import settings

    assert request.max_output_tokens == settings.vision_max_output_tokens
    assert request.num_ctx == settings.vision_num_ctx


def test_extended_review_attributes_track_new_predictions_without_relabeling_legacy():
    original = GarmentFashionMetadata(texture='smooth', layer_role='base')
    corrected = original.model_copy(update={'texture': 'ribbed'})
    assert diff_prediction_fields(snapshot_prediction(original), corrected) == ['texture']
    legacy = {k: v for k, v in snapshot_prediction(original).items() if k not in {'texture', 'layer_role', 'pattern_scale'}}
    assert diff_prediction_fields(legacy, corrected) == []


def test_english_style_response_is_not_rejected_for_hebrew_user_input():
    from app.ai.services.hebrew_style_answer import style_answer_needs_fallback
    assert not style_answer_needs_fallback('Navy pairs well with cream and soft gray. 🤍', user_message='מה מתאים לכחול?', expected_locale='en')
    assert style_answer_needs_fallback('חולצה אדומה', user_message='What works with red?', expected_locale='en')


def test_active_prompts_do_not_instruct_hebrew_output():
    from app.ai.prompts.registry import PromptRegistry
    from app.ai.schemas.intent import AdelleIntent
    prompt = PromptRegistry().build_system_message(AdelleIntent.OUTFIT_RECOMMENDATION, locale='he')
    assert 'in English only' in prompt
    assert 'respond in fluent Hebrew' not in prompt
    assert 'Do not answer in English' not in prompt


def test_malformed_style_contract_recovers_in_product_language():
    import json
    from app.ai.schemas.intent import AdelleIntent
    from app.ai.services.response_validator import ResponseValidator, ValidationContext
    context = ValidationContext(intent=AdelleIntent.STYLE_QUESTION, allowed_item_ids=frozenset(),
        allowed_outfit_ids=frozenset(), user_message='מה מתאים לכחול?', response_locale='en')
    result = ResponseValidator().validate_and_repair(json.dumps({'assistant_message': 'assistant_message: broken contract', 'recommended_item_ids': []}), context)
    assert result.repaired
    assert result.output.assistant_message
    assert not any('\u0590' <= c <= '\u05ff' for c in result.output.assistant_message)


def test_style_prompt_does_not_override_english_for_hebrew_input():
    from app.ai.services.prompt_builder import PromptBuilder, PromptBuildInput
    from app.ai.prompts.registry import PromptRegistry
    from app.ai.schemas.intent import AdelleIntent
    from app.ai.schemas.wardrobe_context import WardrobeContext, UserPreferencesContext, WardrobeSummary
    request = PromptBuilder(PromptRegistry()).build_completion_request(PromptBuildInput(
        intent=AdelleIntent.STYLE_QUESTION, wardrobe_context=WardrobeContext(intent=AdelleIntent.STYLE_QUESTION, user_preferences=UserPreferencesContext(), wardrobe_summary=WardrobeSummary(total_items=0)),
        user_message="מה מתאים לכחול?"))
    assert "in English only" in request.messages[-1].content
    assert "עני בעברית" not in request.messages[-1].content


@pytest.mark.parametrize('module_name', ['app.ai.services.prompt_builder', 'app.ai.persona.prompt_builder'])
def test_product_few_shots_exclude_conflicting_response_language(module_name):
    import importlib
    from app.ai.prompts.examples.library import FewShotExample
    def example(text):
        return FewShotExample(id='language', intents=frozenset(), creativity_levels=frozenset(),
            style_profiles=frozenset(), occasions=frozenset(), user_message='Question', assistant_message=text)
    rendered = importlib.import_module(module_name).PromptBuilder._serialize_few_shot_examples((example('English answer'), example('תשובה בעברית')))
    assert 'English answer' in rendered
    assert '\\u05ea' not in rendered
