"""Synthetic original audit regressions, now enforced without xfails."""

from datetime import timedelta
from threading import Barrier, Thread
from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.core.exceptions import InvalidImageTypeError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.models.category import Category
from app.models.event import Event
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.event_repository import EventRepository
from app.repositories.user_repository import UserRepository
from app.schemas.clothing_item import ClothingItemCreate, GarmentFashionMetadataUpdate
from app.services.auth_service import AuthService
from app.services.clothing_item_service import ClothingItemService
from app.services.event_store_service import EventStoreService
from app.services.garment_analysis_queue import GarmentAnalysisQueue
from sqlalchemy import select


@pytest.fixture
def audit_services(db_session, primary_user, secondary_user, tmp_path, monkeypatch):
    import app.utils.clothing_item_image_storage as storage

    monkeypatch.setattr(storage, "get_uploads_root", lambda: tmp_path)
    category = Category(id=uuid4(), name="Tops", slug=f"qa-{uuid4()}", is_system=True)
    db_session.add(category)
    db_session.commit()
    store = EventStoreService(
        EventRepository(db_session),
        ClothingItemProjection(db_session),
        OutfitProjection(db_session),
    )
    service = ClothingItemService(
        ClothingItemRepository(db_session),
        CategoryRepository(db_session),
        event_store=store,
    )
    return SimpleNamespace(
        db=db_session,
        user=primary_user,
        other=secondary_user,
        category=category,
        service=service,
        store=store,
        root=tmp_path,
        auth=AuthService(UserRepository(db_session), event_store=store),
    )


def new_item(ctx, **kwargs):
    return ctx.service.create_item(
        ctx.user,
        ClothingItemCreate(
            name="QA synthetic garment", category_id=ctx.category.id, **kwargs
        ),
    )


def test_delete_item_preserves_other_users_image(audit_services):
    c = audit_services
    relative = f"clothing-items/{c.other.id}/victim.jpg"
    victim = c.root / relative
    victim.parent.mkdir(parents=True)
    victim.write_bytes(b"synthetic victim file")
    from app.core.exceptions import InvalidImageReferenceError
    with pytest.raises(InvalidImageReferenceError):
        new_item(c, image_path=f"/uploads/{relative}")
    assert victim.exists(), "Deleting A-owned item deleted B-owned file"


def test_account_deletion_erases_personal_event_payload(audit_services):
    c = audit_services
    marker = "QA_PRIVATE_NOTE_936a"
    new_item(c, notes=marker)
    c.auth.delete_account(c.user)
    events = list(c.db.scalars(select(Event)))
    assert all(
        marker not in str(event.payload) for event in events
    ), "Private note survived account deletion"


def test_long_passwords_are_rejected_without_truncation():
    from app.schemas.auth import RegisterRequest
    from pydantic import ValidationError

    for password in ("a" * 73, "ש" * 37):
        with pytest.raises(ValidationError):
            RegisterRequest(email="qa@example.com", password=password, display_name="QA")
    one = "a" * 71 + "b"
    hashed = hash_password(one)
    assert verify_password(one, hashed)
    assert not verify_password("a" * 71 + "c", hashed)
    assert not verify_password(one + "long", hashed)


def test_avatar_rejects_invalid_jpeg(audit_services):
    c = audit_services
    with pytest.raises(InvalidImageTypeError):
        c.auth.upload_avatar(c.user, "avatar.jpg", "image/jpeg", b"not an image")


def test_manual_confirmation_survives_running_analysis(audit_services):
    c = audit_services
    item = new_item(c)
    c.service._update_item_fields(
        user_id=c.user.id, item_id=item.id, updates={"analysis_status": "queued"}
    )

    class ConcurrentAnalyzer:
        def analyze_item(self, *_args, **_kwargs):
            # A deterministic interleaving: user confirms while Vision is running.
            c.service.update_fashion_metadata(
                c.user,
                item.id,
                GarmentFashionMetadataUpdate(
                    fashion_metadata=GarmentFashionMetadata(
                        engine_bucket="top", primary_color="red"
                    )
                ),
            )
            return GarmentFashionMetadata(
                engine_bucket="top",
                primary_color="blue",
                analysis_model="qa-fake-vision",
                scene_type="single_garment",
            )

    c.service._garment_analyzer = ConcurrentAnalyzer()
    result = c.service.process_queued_image_analysis(
        user_id=c.user.id,
        item_id=item.id,
        image_bytes=b"synthetic",
        variants={},
        perceptual_hash=None,
        detected_format="jpeg",
        queue_wait_ms=0,
    )
    assert (
        result.analysis_status == "confirmed"
    ), f"Human confirmation overwritten: {result.analysis_status}"
    assert result.fashion_metadata.primary_color == "red"


def test_queue_saturation_never_blocks_enqueue():
    queue = GarmentAnalysisQueue(max_queue_size=1)
    queue._ensure_started_locked = (
        lambda: None
    )  # worker is occupied; only buffer capacity matters
    barrier = Barrier(16)
    results = []

    def submit(key):
        barrier.wait(timeout=2)
        results.append(queue.enqueue(key, lambda _: None))

    threads = [Thread(target=submit, args=(str(i),), daemon=True) for i in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=0.2)
    assert not any(thread.is_alive() for thread in threads), "Admission must never block"
    assert results.count(True) == 1
    assert results.count(False) == 15
    assert len(queue._known) == 1


def test_expired_token_is_rejected():
    token = create_access_token(uuid4(), expires_delta=timedelta(seconds=-1))
    with pytest.raises(ValueError):
        decode_access_token(token)


def test_cross_user_item_read_is_rejected(audit_services):
    from app.core.exceptions import ClothingItemNotFoundError

    c = audit_services
    item = new_item(c)
    with pytest.raises(ClothingItemNotFoundError):
        c.service.get_item(c.other, item.id)


def test_upload_path_traversal_is_rejected(audit_services):
    from app.utils.clothing_item_image_storage import resolve_local_image_path

    assert resolve_local_image_path("/uploads/../../outside.jpg") is None


def test_removing_absent_garment_cannot_claim_success():
    from app.ai.recommendation.active_outfit_state import ActiveOutfitState
    from app.ai.recommendation.outfit_delta import validate_slot_mutation

    active = ActiveOutfitState(selected_items={"dress": uuid4(), "shoes": uuid4()})
    delta = validate_slot_mutation(
        before=active,
        after=active,
        requested_slots=("outerwear",),
        replace_existing=False,
        remove_existing=True,
    )
    assert not delta.validation_passed
    assert delta.failure_reason == "slot_absent:outerwear"
    assert delta.removed_item_ids == ()
