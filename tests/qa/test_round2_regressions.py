"""Round-two synthetic boundary tests; no model/network/device calls."""
from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import Mock
from uuid import uuid4

import pytest
from PIL import Image
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.schemas.message import MessageCreateRequest
from app.core.exception_handlers import database_error_handler
from app.core.exceptions import ClothingItemNotFoundError, ConversationNotFoundError
from app.models.category import Category
from app.models.calendar_event import CalendarEvent
from app.models.recommendation_event import RecommendationEvent
from app.models.ai_conversation import AIConversation
from app.models.ai_message import AIMessage
from app.models.outfit import Outfit
from app.models.outfit_item import OutfitItem
from app.models.clothing_item import ClothingItem
from app.models.event import Event
from app.repositories.clothing_item_repository import ClothingItemFilters
from app.repositories.conversation_repository import ConversationRepository
from app.schemas.auth import RegisterRequest, LoginRequest, ChangePasswordRequest
from app.schemas.clothing_item import ClothingItemCreate, ClothingItemUpdate, ClothingItemSort, GarmentFashionMetadataUpdate
from tests.qa.test_audit_api import api as api
from tests.qa.test_audit_regressions import audit_services as audit_services, new_item
from tests.ai.test_adelle_service import adelle_service as adelle_service


def jpeg():
    content = BytesIO()
    Image.new('RGB', (32, 32), 'red').save(content, format='JPEG')
    return content.getvalue()


@pytest.mark.parametrize('field', ['name', 'category_id', 'is_favorite', 'analysis_status'])
def test_null_required_update_rejected_but_omitted_and_nullable_allowed(field):
    with pytest.raises(ValidationError):
        ClothingItemUpdate(**{field: None})
    assert ClothingItemUpdate().model_dump(exclude_unset=True) == {}
    assert ClothingItemUpdate(notes=None).model_dump(exclude_unset=True) == {'notes': None}


@pytest.mark.parametrize('password', ['a' * 73, 'ש' * 37])
def test_all_password_boundaries_validate_utf8_bytes(password):
    for cls, data in (
        (RegisterRequest, dict(email='qa@example.com', password=password, display_name='QA')),
        (LoginRequest, dict(email='qa@example.com', password=password)),
        (ChangePasswordRequest, dict(current_password='valid-current', new_password=password)),
        (ChangePasswordRequest, dict(current_password=password, new_password='valid-new')),
    ):
        with pytest.raises(ValidationError):
            cls(**data)


def test_validation_response_does_not_echo_password_or_raw_input(api):
    client, _ = api
    marker = 'SYNTHETIC_PRIVATE_VALUE_' * 4
    result = client.post('/api/v1/auth/register', json={
        'email': 'qa@example.com', 'password': marker, 'display_name': 'QA'})
    assert result.status_code == 422
    assert marker not in result.text
    assert 'input' not in result.text
    assert 'ctx' not in result.text


@pytest.mark.asyncio
async def test_database_errors_do_not_log_statement_parameters(caplog):
    marker = 'SYNTHETIC_PRIVATE_PARAMETER'
    error = DBAPIError('INSERT PRIVATE', {'password': marker}, Exception(marker))
    response = await database_error_handler(None, error)
    assert response.status_code == 503
    assert marker not in caplog.text
    assert 'INSERT PRIVATE' not in caplog.text


def test_avatar_normalizes_pixels_and_preserves_previous_on_bad_replacement(audit_services):
    c = audit_services
    result = c.auth.upload_avatar(c.user, 'avatar.png', 'image/png', jpeg())
    from app.utils.clothing_item_image_storage import resolve_owned_image_path
    from app.core.exceptions import InvalidImageTypeError
    saved = resolve_owned_image_path(result.avatar_url, user_id=c.user.id, subdir='user-avatars')
    assert saved is not None and saved.exists()
    with Image.open(saved) as image:
        assert image.format == 'JPEG'
    with pytest.raises(InvalidImageTypeError):
        c.auth.upload_avatar(c.user, 'bad.jpg', 'image/jpeg', b'not an image')
    assert saved.exists()
    assert c.auth.get_current_user_profile(c.user).avatar_url == result.avatar_url


def test_full_garment_to_adele_flow_mocked_vision(audit_services, adelle_service):
    c = audit_services
    c.service._garment_analyzer = Mock()
    c.service._garment_analyzer.analyze_item.return_value = GarmentFashionMetadata(
        engine_bucket='top', primary_color='blue', scene_type='single_garment',
        analysis_model='synthetic-vision')
    top = new_item(c)
    analyzed = c.service.upload_image(c.user, top.id, 'synthetic.jpg', 'image/jpeg', jpeg())
    assert analyzed.analysis_status == 'pending_review'
    assert analyzed.fashion_metadata.primary_color == 'blue'
    reviewed = c.service.update_fashion_metadata(c.user, top.id, GarmentFashionMetadataUpdate(
        fashion_metadata=GarmentFashionMetadata(engine_bucket='top', primary_color='red')))
    assert reviewed.analysis_status == 'confirmed'
    assert reviewed.fashion_metadata.primary_color == 'red'
    ids = {top.id}
    for name, bucket, color in [('Bottoms', 'bottom', 'beige'), ('Shoes', 'shoe', 'white')]:
        category = Category(id=uuid4(), name=name, slug=name.lower(), is_system=True)
        c.db.add(category)
        c.db.commit()
        item = c.service.create_item(c.user, ClothingItemCreate(
            name='Synthetic ' + name, category_id=category.id, color=color, season='Summer', occasion='Casual'))
        c.service.update_fashion_metadata(c.user, item.id, GarmentFashionMetadataUpdate(
            fashion_metadata=GarmentFashionMetadata(engine_bucket=bucket, primary_color=color)))
        ids.add(item.id)
    retrieved = c.service.list_items(c.user, ClothingItemFilters(), ClothingItemSort.NEWEST)
    assert {item.id for item in retrieved.items} == ids
    assert all(item.analysis_status == 'confirmed' for item in retrieved.items)
    assert c.service.list_items(c.other, ClothingItemFilters(), ClothingItemSort.NEWEST).total == 0
    provider = adelle_service._outfit_wardrobe_provider
    assert {item.id for item in provider.get_index(c.user.id).all_items()} == ids
    assert provider.get_index(c.other.id).all_items() == []
    conversation = ConversationRepository(c.db).create(c.user.id, 'Synthetic QA flow')
    response = adelle_service.send_message(c.user, conversation.id, MessageCreateRequest(
        content='What should I wear for a casual summer day?', locale='en'))
    outfit = response.structured_response.generated_outfit
    assert outfit is not None
    assert set(outfit.item_ids) == ids
    follow = adelle_service.send_message(c.user, conversation.id, MessageCreateRequest(
        content='Show me another option.', locale='en'))
    assert follow.assistant_message.content
    assert c.service.get_item(c.user, top.id).fashion_metadata.primary_color == 'red'
    with pytest.raises(ConversationNotFoundError):
        adelle_service.send_message(c.other, conversation.id, MessageCreateRequest(content='Show my outfit'))
    with pytest.raises(ClothingItemNotFoundError):
        c.service.process_queued_image_analysis(user_id=c.other.id, item_id=top.id,
            image_bytes=b'synthetic', variants={}, perceptual_hash=None, detected_format='jpeg', queue_wait_ms=0)
    adelle_service._llm_gateway.complete.assert_not_called()


def test_account_deletion_covers_all_relational_private_stores(audit_services):
    c = audit_services
    retained = {}
    for user in (c.user, c.other):
        category = Category(id=uuid4(), name=f'Private category {user.id}', slug=str(uuid4()), user_id=user.id, is_system=False)
        c.db.add(category)
        c.db.flush()
        item = ClothingItem(id=uuid4(), user_id=user.id, category_id=category.id, name='Synthetic private')
        outfit = Outfit(id=uuid4(), user_id=user.id, name='Synthetic outfit')
        chat = AIConversation(id=uuid4(), user_id=user.id, title='Synthetic chat')
        c.db.add_all([item, outfit, chat])
        c.db.flush()
        c.db.add_all([
            OutfitItem(outfit_id=outfit.id, clothing_item_id=item.id),
            AIMessage(conversation_id=chat.id, role='user', content='Synthetic private message'),
            CalendarEvent(user_id=user.id, title='Synthetic event', starts_at=datetime.now(timezone.utc), occasion='casual', outfit_id=outfit.id),
            RecommendationEvent(user_id=user.id, event_type='synthetic', context={'private': 'synthetic'}),
        ])
        retained[user.id] = (category.id, item.id, outfit.id, chat.id)
    c.db.commit()
    other_id = c.other.id
    c.auth.delete_account(c.user)
    for model in (CalendarEvent, RecommendationEvent, Outfit, ClothingItem, AIConversation):
        rows = list(c.db.scalars(select(model)))
        assert len(rows) == 1 and rows[0].user_id == other_id
    for model in (OutfitItem, AIMessage):
        assert len(list(c.db.scalars(select(model)))) == 1
    assert c.db.get(Category, retained[other_id][0]) is not None


def test_queued_job_after_account_deletion_cannot_restore_garment(audit_services):
    c = audit_services
    item = new_item(c)
    owner = c.user.id
    c.auth.delete_account(c.user)
    analyzer = Mock()
    c.service._garment_analyzer = analyzer
    with pytest.raises(ClothingItemNotFoundError):
        c.service.process_queued_image_analysis(user_id=owner, item_id=item.id,
            image_bytes=b'synthetic', variants={}, perceptual_hash=None, detected_format='jpeg', queue_wait_ms=0)
    analyzer.analyze_item.assert_not_called()
    assert c.db.get(ClothingItem, item.id) is None
    assert list(c.db.scalars(select(Event).where(Event.user_id == owner))) == []


def test_account_erasure_invalidates_cached_private_index(audit_services, adelle_service):
    c = audit_services
    item = new_item(c)
    c.service.update_fashion_metadata(c.user, item.id, GarmentFashionMetadataUpdate(
        fashion_metadata=GarmentFashionMetadata(engine_bucket='top', primary_color='red')))
    provider = adelle_service._outfit_wardrobe_provider
    index = provider.get_index(c.user.id)
    from app.ai.wardrobe_index.cache import WardrobeIndexCacheKey
    key = WardrobeIndexCacheKey(user_id=c.user.id, wardrobe_version=index.version_token)
    assert provider._cache.get(key) is not None
    c.auth.delete_account(c.user)
    assert provider._cache.get(key) is None, 'Erased private snapshot remains in process cache'
