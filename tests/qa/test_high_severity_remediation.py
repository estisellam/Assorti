"""Adversarial verification of only QA-01/02/05/11. All accounts/files are synthetic."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.core.exceptions import InvalidImageReferenceError
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.events.replay import ProjectionReplayService
from app.models.event import Event
from app.repositories.event_repository import EventRepository
from app.schemas.clothing_item import (
    ClothingItemCreate,
    ClothingItemUpdate,
    GarmentFashionMetadataUpdate,
)
from app.utils.clothing_item_image_storage import (
    delete_clothing_item_image,
    delete_user_avatar,
    resolve_owned_image_path,
    save_clothing_item_image,
)
from sqlalchemy import select

from tests.qa.test_audit_regressions import audit_services as audit_services
from tests.qa.test_audit_regressions import new_item


def fixture_file(c, owner=None, subdir="clothing-items"):
    relative = f"{subdir}/{(owner or c.user).id}/{uuid4()}.jpg"
    path = c.root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"synthetic bytes")
    return f"/uploads/{relative}", path


def confirm(c, item_id, color="red"):
    return c.service.update_fashion_metadata(
        c.user,
        item_id,
        GarmentFashionMetadataUpdate(
            fashion_metadata=GarmentFashionMetadata(
                engine_bucket="top", primary_color=color
            )
        ),
    )


def test_foreign_reference_rejected_on_create_update_and_review(audit_services):
    c = audit_services
    foreign, path = fixture_file(c, c.other)
    with pytest.raises(InvalidImageReferenceError):
        new_item(c, image_path=foreign)
    item = new_item(c)
    with pytest.raises(InvalidImageReferenceError):
        c.service.update_item(c.user, item.id, ClothingItemUpdate(image_path=foreign))
    with pytest.raises(InvalidImageReferenceError):
        c.service.update_fashion_metadata(
            c.user,
            item.id,
            GarmentFashionMetadataUpdate(
                fashion_metadata=GarmentFashionMetadata(
                    image_variants={"original": foreign}
                )
            ),
        )
    assert path.exists()


def test_storage_refuses_foreign_and_avatar_scope_but_deletes_owned_file(
    audit_services,
):
    c = audit_services
    foreign, theirs = fixture_file(c, c.other)
    avatar, their_avatar = fixture_file(c, c.other, "user-avatars")
    own, mine = fixture_file(c)
    delete_clothing_item_image(foreign, user_id=c.user.id)
    delete_user_avatar(avatar, user_id=c.user.id)
    delete_clothing_item_image(avatar, user_id=c.user.id)
    assert theirs.exists() and their_avatar.exists()
    delete_clothing_item_image(own, user_id=c.user.id)
    assert not mine.exists()


def test_legacy_poisoned_variants_cannot_delete_foreign_files(audit_services):
    c = audit_services
    foreign, victim = fixture_file(c, c.other)
    item = new_item(c)
    # Bypass request validation to simulate poisoned rows from before remediation.
    c.service._update_item_fields(
        user_id=c.user.id,
        item_id=item.id,
        updates={
            "image_path": foreign,
            "fashion_metadata": {"image_variants": {"original": foreign}},
        },
    )
    c.service.delete_item(c.user, item.id)
    assert victim.exists()


def test_symlink_and_traversal_cannot_escape_owner(audit_services):
    c = audit_services
    foreign, victim = fixture_file(c, c.other)
    owner_dir = c.root / "clothing-items" / str(c.user.id)
    owner_dir.mkdir(parents=True)
    (owner_dir / "alias.jpg").symlink_to(victim)
    for path in (
        f"/uploads/clothing-items/{c.user.id}/alias.jpg",
        f"/uploads/clothing-items/{c.user.id}/../{c.other.id}/{victim.name}",
    ):
        assert resolve_owned_image_path(path, user_id=c.user.id) is None
        delete_clothing_item_image(path, user_id=c.user.id)
    with pytest.raises(InvalidImageReferenceError):
        save_clothing_item_image(c.user.id, f"../{c.other.id}/new.jpg", b"synthetic")
    assert victim.exists()


def test_erasure_purges_nested_payload_metadata_and_preserves_other_account_and_replay(
    audit_services,
):
    c = audit_services
    own_path, own_file = fixture_file(c)
    other_path, other_file = fixture_file(c, c.other)
    item = new_item(c, notes="synthetic private note", image_path=own_path)
    other = c.service.create_item(
        c.other,
        ClothingItemCreate(
            name="Other", category_id=c.category.id, image_path=other_path
        ),
    )
    c.service._update_item_fields(
        user_id=c.user.id,
        item_id=item.id,
        updates={
            "fashion_metadata": {
                "vision_raw": {"nested": ["synthetic private content"]}
            }
        },
    )
    old = c.db.scalar(select(Event).where(Event.aggregate_id == str(item.id)))
    old.user_id = None  # historical event in this still-owned stream
    old.event_metadata = {"nested": {"private": "synthetic private content"}}
    # A malicious reference to B's path must not authorize deleting B's file.
    c.user.avatar_url = other_path
    c.db.commit()
    other_events_before = [
        (e.id, e.payload, e.event_metadata)
        for e in c.db.scalars(select(Event).where(Event.user_id == c.other.id))
    ]
    owner_id = c.user.id
    c.auth.delete_account(c.user)
    assert not own_file.exists() and other_file.exists()
    assert (
        list(c.db.scalars(select(Event).where(Event.aggregate_id == str(item.id))))
        == []
    )
    remaining = [
        (e.id, e.payload, e.event_metadata)
        for e in c.db.scalars(select(Event).where(Event.user_id == c.other.id))
    ]
    assert remaining == other_events_before
    replay = ProjectionReplayService(
        c.db,
        c.store,
        EventRepository(c.db),
        ClothingItemProjection(c.db),
        OutfitProjection(c.db),
    )
    replay.replay_all()
    from app.models.clothing_item import ClothingItem

    assert c.db.get(ClothingItem, item.id) is None
    assert c.db.get(ClothingItem, other.id).user_id == c.other.id
    assert all(str(owner_id) not in str(e.payload) for e in c.db.scalars(select(Event)))


def test_account_erasure_unlinks_owner_directory_symlink_without_following_it(
    audit_services,
):
    c = audit_services
    _, victim = fixture_file(c, c.other)
    link = c.root / "clothing-items" / str(c.user.id)
    link.symlink_to(victim.parent, target_is_directory=True)
    c.auth.delete_account(c.user)
    assert victim.exists() and not link.is_symlink()


@pytest.mark.parametrize("failure", [False, True])
def test_human_confirmation_wins_over_analysis_success_or_failure(
    audit_services, failure
):
    c = audit_services
    item = new_item(c)
    c.service._update_item_fields(
        user_id=c.user.id, item_id=item.id, updates={"analysis_status": "queued"}
    )

    def analyze(*args, **kwargs):
        confirm(c, item.id)
        if failure:
            raise RuntimeError("synthetic model failure")
        return GarmentFashionMetadata(
            engine_bucket="top", primary_color="blue", analysis_model="fake"
        )

    c.service._garment_analyzer = SimpleNamespace(analyze_item=analyze)
    result = c.service.process_queued_image_analysis(
        user_id=c.user.id,
        item_id=item.id,
        image_bytes=b"synthetic",
        variants={},
        perceptual_hash=None,
        detected_format="jpeg",
        queue_wait_ms=0,
    )
    assert result.analysis_status == "confirmed"
    assert result.fashion_metadata.primary_color == "red"


@pytest.mark.parametrize("stage", ["model_success", "model_failure", "provenance"])
def test_separate_session_concurrent_confirmation_wins(tmp_path, stage):
    from threading import Event as Signal
    from threading import Thread

    from app.database.database import Base
    from app.models.category import Category
    from app.models.user import User
    from app.repositories.category_repository import CategoryRepository
    from app.repositories.clothing_item_repository import ClothingItemRepository
    from app.services.clothing_item_service import ClothingItemService
    from app.services.event_store_service import EventStoreService
    from sqlalchemy import create_engine, event
    from sqlalchemy.orm import Session

    engine = create_engine(
        f'sqlite:///{tmp_path / "concurrent.sqlite"}',
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def enable_integrity(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA journal_mode=WAL")

    Base.metadata.create_all(engine)

    def service(db, analyzer=None):
        return ClothingItemService(
            ClothingItemRepository(db),
            CategoryRepository(db),
            garment_analyzer=analyzer,
            event_store=EventStoreService(
                EventRepository(db), ClothingItemProjection(db), OutfitProjection(db)
            ),
        )

    started, release = Signal(), Signal()
    errors, results = [], []
    with Session(engine) as db:
        user = User(
            id=uuid4(),
            email="concurrent@example.com",
            password_hash="synthetic",
            display_name="QA",
        )
        category = Category(id=uuid4(), name="Top", slug="qa", is_system=True)
        db.add_all([user, category])
        db.commit()
        owner_id = user.id
        primary = service(db)
        item = primary.create_item(
            user, ClothingItemCreate(name="Synthetic", category_id=category.id)
        )
        primary._update_item_fields(
            user_id=owner_id, item_id=item.id, updates={"analysis_status": "queued"}
        )
        item_id = item.id

    def wait_for_confirmation():
        started.set()
        if not release.wait(5):
            raise AssertionError("test confirmation did not release worker")

    class PausedAnalyzer:
        def analyze_item(self, *_args, **_kwargs):
            if stage != "provenance":
                wait_for_confirmation()
            if stage == "model_failure":
                raise RuntimeError("synthetic failure")
            return GarmentFashionMetadata(
                engine_bucket="top", primary_color="blue", analysis_model="fake"
            )

    def worker():
        try:
            with Session(engine) as db:
                analysis = service(db, PausedAnalyzer())
                if stage == "provenance":
                    analysis._find_duplicate = lambda *a, **kw: (
                        wait_for_confirmation(),
                        None,
                    )[1]
                result = analysis.process_queued_image_analysis(
                    user_id=owner_id,
                    item_id=item_id,
                    image_bytes=b"synthetic",
                    variants={},
                    perceptual_hash="abc",
                    detected_format="jpeg",
                    queue_wait_ms=0,
                )
                results.append(
                    (result.analysis_status, result.fashion_metadata.primary_color)
                )
        except Exception as exc:
            errors.append(type(exc).__name__)

    thread = Thread(target=worker, daemon=True)
    thread.start()
    try:
        assert started.wait(5), "worker did not reach controlled interleaving"
        with Session(engine) as db:
            user = db.get(User, owner_id)
            service(db).update_fashion_metadata(
                user,
                item_id,
                GarmentFashionMetadataUpdate(
                    fashion_metadata=GarmentFashionMetadata(
                        engine_bucket="top", primary_color="red"
                    )
                ),
            )
    finally:
        release.set()
        thread.join(5)
    assert not thread.is_alive() and not errors
    with Session(engine) as db:
        result = service(db).get_item_by_user_id(owner_id, item_id)
        assert result.analysis_status == "confirmed"
        assert result.fashion_metadata.primary_color == "red"
    assert results == [("confirmed", "red")]
    engine.dispose()


def test_confirmation_arriving_between_version_check_and_append_wins(
    audit_services, monkeypatch
):
    c = audit_services
    item = new_item(c)
    version = c.store.load_clothing_aggregate(item.id).version
    repository = c.store._event_repository
    append = repository.append_many
    once = False

    def race(**kwargs):
        nonlocal once
        if not once:
            once = True
            confirm(c, item.id)
        return append(**kwargs)

    monkeypatch.setattr(repository, "append_many", race)
    result = c.service._save_analysis_update(
        user_id=c.user.id,
        item_id=item.id,
        expected_version=version,
        updates={"analysis_status": "failed"},
    )
    assert result is None
    assert c.service.get_item(c.user, item.id).analysis_status == "confirmed"


def test_human_confirmation_retries_if_ai_wins_first_append(
    audit_services, monkeypatch
):
    c = audit_services
    item = new_item(c)
    append = c.store._event_repository.append_many
    once = False

    def race(**kwargs):
        nonlocal once
        if not once:
            once = True
            c.service._update_item_fields(
                user_id=c.user.id,
                item_id=item.id,
                updates={"analysis_status": "pending_review"},
            )
        return append(**kwargs)

    monkeypatch.setattr(c.store._event_repository, "append_many", race)
    assert confirm(c, item.id).analysis_status == "confirmed"
    assert c.service.get_item(c.user, item.id).fashion_metadata.primary_color == "red"


def test_owned_read_rejects_other_user_and_absolute_local_files(audit_services):
    from app.ai.garment_analysis.analyzer import load_item_image_bytes

    c = audit_services
    foreign, victim = fixture_file(c, c.other)
    assert load_item_image_bytes(foreign, user_id=c.user.id) is None
    assert load_item_image_bytes(str(victim), user_id=c.user.id) is None
    assert load_item_image_bytes(foreign, user_id=c.other.id) == b"synthetic bytes"


def test_unrelated_favorite_edit_does_not_strand_analysis(audit_services):
    c = audit_services
    item = new_item(c)
    c.service._update_item_fields(
        user_id=c.user.id, item_id=item.id, updates={"analysis_status": "queued"}
    )

    def analyze(*args, **kwargs):
        c.service.update_item(c.user, item.id, ClothingItemUpdate(is_favorite=True))
        return GarmentFashionMetadata(
            engine_bucket="top", primary_color="blue", analysis_model="fake"
        )

    c.service._garment_analyzer = SimpleNamespace(analyze_item=analyze)
    result = c.service.process_queued_image_analysis(
        user_id=c.user.id,
        item_id=item.id,
        image_bytes=b"synthetic",
        variants={},
        perceptual_hash=None,
        detected_format="jpeg",
        queue_wait_ms=0,
    )
    assert result.is_favorite
    assert result.analysis_status == "pending_review"
    assert result.fashion_metadata.primary_color == "blue"


def synthetic_jpeg():
    from io import BytesIO
    from PIL import Image
    buffer = BytesIO()
    Image.new('RGB', (16, 16), '#123456').save(buffer, format='JPEG')
    return buffer.getvalue()


def test_explicit_reanalysis_preserved_but_newer_confirmation_wins(audit_services, monkeypatch):
    import app.services.clothing_item_service as module
    c = audit_services
    own, file = fixture_file(c)
    file.write_bytes(synthetic_jpeg())
    item = new_item(c, image_path=own)
    confirm(c, item.id)
    calls = []
    def analyze(*args, **kwargs):
        calls.append(True)
        return GarmentFashionMetadata(engine_bucket='top', primary_color='blue', analysis_model='fake')
    c.service._garment_analyzer = SimpleNamespace(analyze_item=analyze)
    assert c.service.reanalyze_item(c.user, item.id).analysis_status == 'pending_review'
    assert calls == [True]
    confirm(c, item.id)
    original = module.normalize_garment_images
    def confirm_during_decode(*args, **kwargs):
        confirm(c, item.id, 'green')
        return original(*args, **kwargs)
    monkeypatch.setattr(module, 'normalize_garment_images', confirm_during_decode)
    result = c.service.reanalyze_item(c.user, item.id)
    assert result.analysis_status == 'confirmed'
    assert result.fashion_metadata.primary_color == 'green'
    assert calls == [True]


def test_upload_queue_state_cannot_reset_confirmation_after_image_write(audit_services, monkeypatch):
    c = audit_services
    item = new_item(c)
    original = c.service.update_item
    def confirm_after_image_write(*args, **kwargs):
        response = original(*args, **kwargs)
        confirm(c, item.id)
        return response
    monkeypatch.setattr(c.service, 'update_item', confirm_after_image_write)
    c.service._analysis_queue = SimpleNamespace(enqueue=lambda *args: True)
    result = c.service.upload_image(c.user, item.id, filename='synthetic.jpg',
        content_type='image/jpeg', content=synthetic_jpeg())
    assert result.analysis_status == 'confirmed'
    assert result.fashion_metadata.primary_color == 'red'
