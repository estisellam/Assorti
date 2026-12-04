"""Background garment analysis queue and upload lifecycle tests."""

from __future__ import annotations

import threading
from collections.abc import Callable
from functools import lru_cache
from io import BytesIO
from uuid import UUID, uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.ai.cache.wardrobe_version import WardrobeVersionSignature
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.ai.wardrobe_index.provider import CachedOutfitWardrobeProvider
from app.core.security import hash_password
from app.database.database import Base
from app.events.projections import ClothingItemProjection, OutfitProjection
from app.events.types import AggregateType
from app.models.category import Category
from app.models.user import User
from app.repositories.category_repository import CategoryRepository
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.event_repository import EventRepository
from app.schemas.clothing_item import ClothingItemCreate
from app.services.clothing_item_service import ClothingItemService
from app.services.event_store_service import EventStoreService
from app.services.garment_analysis_queue import GarmentAnalysisQueue


@lru_cache(maxsize=1)
def _jpeg_bytes() -> bytes:
    from PIL import Image

    image = Image.new("RGB", (32, 48), color=(180, 24, 38))
    buffer = BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


class CapturingQueue:
    def __init__(self) -> None:
        self.jobs: dict[str, Callable[[int], None]] = {}

    def enqueue(self, key: str, job: Callable[[int], None]) -> bool:
        if key in self.jobs:
            return False
        self.jobs[key] = job
        return True

    def run_one(self, item_id: UUID) -> None:
        self.jobs[f"clothing-analysis:{item_id}"](0)


class SaturatedQueue:
    def enqueue(self, key: str, job: Callable[[int], None]) -> bool:
        return False

    def is_known(self, key: str) -> bool:
        return False


class FakeAnalyzer:
    def __init__(self, metadata: GarmentFashionMetadata | None = None, *, fail: bool = False) -> None:
        self.calls = 0
        self.fail = fail
        self.metadata = metadata or GarmentFashionMetadata(
            engine_bucket="dress",
            category="Dress",
            subcategory="dress",
            primary_color="red",
            analysis_model="test-vision",
        )

    def analyze_item(self, item, *, image_bytes=None, timing=None):  # noqa: ANN001
        self.calls += 1
        if self.fail:
            raise RuntimeError("vision failed")
        return self.metadata


class FakeWardrobeVersionService:
    def compute_signature(self, user_id: UUID) -> WardrobeVersionSignature:
        return WardrobeVersionSignature(token="test", item_count=2, outfit_count=0)


class RunnerAnalyzer:
    calls = 0
    fail_first = False

    def __init__(self, **_kwargs) -> None:  # noqa: ANN003
        pass

    def analyze_item(self, item, *, image_bytes=None, timing=None):  # noqa: ANN001
        type(self).calls += 1
        if type(self).fail_first and type(self).calls == 1:
            raise RuntimeError("first analysis failed")
        return GarmentFashionMetadata(
            engine_bucket="dress",
            category="Dress",
            subcategory="dress",
            primary_color="red",
            analysis_model="test-background-vision",
        )


def _service(db_session, analyzer: FakeAnalyzer, queue: CapturingQueue | None) -> ClothingItemService:
    event_store = EventStoreService(
        EventRepository(db_session),
        clothing_projection=ClothingItemProjection(db_session),
        outfit_projection=OutfitProjection(db_session),
    )
    return ClothingItemService(
        ClothingItemRepository(db_session),
        CategoryRepository(db_session),
        garment_analyzer=analyzer,  # type: ignore[arg-type]
        event_store=event_store,
        analysis_queue=queue,  # type: ignore[arg-type]
    )


def _patch_job_runner(monkeypatch, service: ClothingItemService) -> None:
    def run_in_test_session(**kwargs) -> None:  # noqa: ANN003
        service.process_queued_image_analysis(**kwargs)

    monkeypatch.setattr(
        "app.services.clothing_analysis_jobs.run_clothing_analysis_job",
        run_in_test_session,
    )


def _category(db_session, *, name: str = "Dress", slug: str = "dress") -> Category:
    category = Category(id=uuid4(), name=name, slug=slug)
    db_session.add(category)
    db_session.commit()
    return category


def _create_item(service: ClothingItemService, user, category: Category, name: str = "New item"):
    return service.create_item(user, ClothingItemCreate(name=name, category_id=category.id))


def _file_session_factory(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'background-analysis.sqlite3'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    return sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _seed_file_db(session_factory):
    db = session_factory()
    user = User(
        id=uuid4(),
        email=f"{uuid4()}@example.com",
        password_hash=hash_password("password123"),
        display_name="Upload User",
    )
    category = Category(id=uuid4(), name=f"Dress {uuid4()}", slug=f"dress-{uuid4()}")
    # Match registration's durable lifecycle state in this separate synthetic DB.
    from app.models.account_lifecycle import AccountLifecycle
    db.add_all([user, category, AccountLifecycle(user_id=user.id, state="active", generation=0)])
    db.commit()
    db.refresh(user)
    db.refresh(category)
    return db, user, category


def _patch_runner_dependencies(monkeypatch) -> None:
    RunnerAnalyzer.calls = 0
    RunnerAnalyzer.fail_first = False
    monkeypatch.setattr("app.services.clothing_analysis_jobs.GarmentAnalyzer", RunnerAnalyzer)
    monkeypatch.setattr("app.services.clothing_analysis_jobs.build_ollama_gateway", lambda **_kwargs: object())
    monkeypatch.setattr("app.services.clothing_analysis_jobs.build_vision_provider", lambda *_args, **_kwargs: object())


def test_upload_returns_queued_before_vision_completion(primary_user, db_session) -> None:
    category = _category(db_session)
    queue = CapturingQueue()
    analyzer = FakeAnalyzer()
    service = _service(db_session, analyzer, queue)
    item = _create_item(service, primary_user, category)

    uploaded = service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())

    assert uploaded.analysis_status == "queued"
    assert analyzer.calls == 0
    assert f"clothing-analysis:{item.id}" in queue.jobs


def test_multiple_uploads_are_accepted_without_waiting_for_prior_analysis(primary_user, db_session) -> None:
    category = _category(db_session)
    queue = CapturingQueue()
    analyzer = FakeAnalyzer()
    service = _service(db_session, analyzer, queue)
    first = _create_item(service, primary_user, category, "First")
    second = _create_item(service, primary_user, category, "Second")

    first_uploaded = service.upload_image(primary_user, first.id, "first.jpg", "image/jpeg", _jpeg_bytes())
    second_uploaded = service.upload_image(primary_user, second.id, "second.jpg", "image/jpeg", _jpeg_bytes())

    assert first_uploaded.analysis_status == "queued"
    assert second_uploaded.analysis_status == "queued"
    assert analyzer.calls == 0
    assert set(queue.jobs) == {f"clothing-analysis:{first.id}", f"clothing-analysis:{second.id}"}


def test_worker_concurrency_one_runs_jobs_sequentially() -> None:
    queue = GarmentAnalysisQueue(concurrency=1)
    first_started = threading.Event()
    release_first = threading.Event()
    second_started = threading.Event()
    order: list[str] = []

    def first(_queue_wait_ms: int) -> None:
        order.append("first-start")
        first_started.set()
        assert release_first.wait(2)
        order.append("first-end")

    def second(_queue_wait_ms: int) -> None:
        order.append("second-start")
        second_started.set()

    assert queue.enqueue("first", first) is True
    assert queue.enqueue("second", second) is True
    assert first_started.wait(2)
    assert not second_started.wait(0.1)
    release_first.set()
    assert second_started.wait(2)
    assert order == ["first-start", "first-end", "second-start"]


def test_classification_is_not_cancelled_when_the_screen_request_is_cancelled() -> None:
    from uuid import uuid4

    from app.ai.cancellation import begin_request, current_cancellation, end_request

    queue = GarmentAnalysisQueue(concurrency=1)
    started = threading.Event()
    seen: dict[str, object] = {}

    def job(_queue_wait_ms: int) -> None:
        seen["cancellation"] = current_cancellation()
        started.set()

    cancellation = begin_request(uuid4(), "leave-the-photo")
    try:
        assert queue.enqueue("garment", job) is True
        assert started.wait(2)
        assert seen["cancellation"] is None
    finally:
        end_request(cancellation)


def test_deleted_garment_is_not_classified() -> None:
    queue = GarmentAnalysisQueue(concurrency=1)
    ran = threading.Event()
    release = threading.Event()
    started = threading.Event()

    def blocker(_queue_wait_ms: int) -> None:
        started.set()
        assert release.wait(2)

    def classify(_queue_wait_ms: int) -> None:
        ran.set()

    assert queue.enqueue("clothing-analysis:hold", blocker) is True
    assert started.wait(2)
    assert queue.enqueue("clothing-analysis:gone", classify) is True
    assert queue.cancel("clothing-analysis:gone") is True
    release.set()
    queue._queue.join()  # noqa: SLF001 - wait until the cancelled job is dropped
    assert not ran.is_set()


def test_running_classification_stops_when_the_garment_is_deleted() -> None:
    from app.services.garment_analysis_queue import analysis_cancelled, bind_analysis_cancel

    queue = GarmentAnalysisQueue(concurrency=1)
    started = threading.Event()
    release = threading.Event()
    seen: dict[str, bool] = {}

    def job(_queue_wait_ms: int) -> None:
        bind_analysis_cancel("clothing-analysis:live")
        started.set()
        assert release.wait(2)
        seen["cancelled"] = analysis_cancelled()

    assert queue.enqueue("clothing-analysis:live", job) is True
    assert started.wait(2)
    assert queue.cancel("clothing-analysis:live") is True
    release.set()
    queue._queue.join()  # noqa: SLF001 - wait until the running job observes the stop
    assert seen["cancelled"] is True


def test_deleting_the_garment_cancels_classification(primary_user, db_session, monkeypatch) -> None:
    cancelled: list[str] = []

    class RecordingQueue:
        def cancel(self, key: str) -> bool:
            cancelled.append(key)
            return True

    monkeypatch.setattr(
        "app.services.clothing_item_service.get_garment_analysis_queue",
        lambda: RecordingQueue(),
    )
    category = _category(db_session)
    service = _service(db_session, FakeAnalyzer(), None)
    item = _create_item(service, primary_user, category)

    service.delete_item(primary_user, item.id)

    assert cancelled == [f"clothing-analysis:{item.id}"]


def test_background_queue_is_bounded() -> None:
    queue = GarmentAnalysisQueue(concurrency=1, max_queue_size=1)
    release_first = threading.Event()
    first_started = threading.Event()

    def blocked(_queue_wait_ms: int) -> None:
        first_started.set()
        assert release_first.wait(2)

    assert queue.enqueue("first", blocked) is True
    assert first_started.wait(2)
    try:
        # max_queue_size bounds waiting work, excluding the running worker.
        assert queue.enqueue("second", lambda _queue_wait_ms: None) is True
        assert queue.enqueue("third", lambda _queue_wait_ms: None) is False
        assert not queue.is_known("third")
        assert queue.enqueue("first", blocked) is False
    finally:
        release_first.set()
        queue._queue.join()  # noqa: SLF001 - wait for bounded queue cleanup


def test_upload_marks_failed_when_analysis_queue_is_full(primary_user, db_session) -> None:
    category = _category(db_session)
    service = _service(db_session, FakeAnalyzer(), SaturatedQueue())  # type: ignore[arg-type]
    item = _create_item(service, primary_user, category)

    uploaded = service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())

    assert uploaded.analysis_status == "failed"
    assert uploaded.image_path


def test_retry_recovers_after_queue_saturation(primary_user, db_session, monkeypatch) -> None:
    category = _category(db_session)
    saturated_service = _service(db_session, FakeAnalyzer(), SaturatedQueue())  # type: ignore[arg-type]
    item = _create_item(saturated_service, primary_user, category)
    saturated_service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())
    assert saturated_service.get_item(primary_user, item.id).analysis_status == "failed"

    queue = CapturingQueue()
    service = _service(db_session, FakeAnalyzer(), queue)
    _patch_job_runner(monkeypatch, service)
    retried = service.reanalyze_item(primary_user, item.id)
    assert retried.analysis_status == "queued"
    queue.run_one(item.id)
    assert service.get_item(primary_user, item.id).analysis_status == "pending_review"


def test_successful_background_analysis_persists_ready_to_review_metadata(primary_user, db_session, monkeypatch) -> None:
    category = _category(db_session)
    queue = CapturingQueue()
    analyzer = FakeAnalyzer()
    service = _service(db_session, analyzer, queue)
    _patch_job_runner(monkeypatch, service)
    item = _create_item(service, primary_user, category)
    service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())

    queue.run_one(item.id)

    updated = service.get_item(primary_user, item.id)
    assert updated.analysis_status == "pending_review"
    assert updated.fashion_metadata is not None
    assert updated.fashion_metadata.analysis_model == "test-vision"
    assert updated.fashion_metadata.image_variants


def test_failed_background_analysis_keeps_garment_and_marks_failed(primary_user, db_session, monkeypatch) -> None:
    category = _category(db_session)
    queue = CapturingQueue()
    analyzer = FakeAnalyzer(fail=True)
    service = _service(db_session, analyzer, queue)
    _patch_job_runner(monkeypatch, service)
    item = _create_item(service, primary_user, category)
    service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())

    queue.run_one(item.id)

    updated = service.get_item(primary_user, item.id)
    assert updated.id == item.id
    assert updated.image_path
    assert updated.analysis_status == "failed"


def test_retry_failed_analysis_queues_exactly_one_new_job(primary_user, db_session, monkeypatch) -> None:
    category = _category(db_session)
    queue = CapturingQueue()
    analyzer = FakeAnalyzer(fail=True)
    service = _service(db_session, analyzer, queue)
    _patch_job_runner(monkeypatch, service)
    item = _create_item(service, primary_user, category)
    service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())
    queue.run_one(item.id)

    queue.jobs.clear()
    retried = service.reanalyze_item(primary_user, item.id)
    service.reanalyze_item(primary_user, item.id)

    assert retried.analysis_status == "queued"
    assert list(queue.jobs) == [f"clothing-analysis:{item.id}"]


def test_duplicate_upload_request_does_not_create_concurrent_vision_jobs(primary_user, db_session) -> None:
    category = _category(db_session)
    queue = CapturingQueue()
    analyzer = FakeAnalyzer()
    service = _service(db_session, analyzer, queue)
    item = _create_item(service, primary_user, category)

    service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())
    service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())

    assert list(queue.jobs) == [f"clothing-analysis:{item.id}"]
    assert analyzer.calls == 0


def test_background_analysis_continues_without_client_state(primary_user, db_session, monkeypatch) -> None:
    category = _category(db_session)
    queue = CapturingQueue()
    analyzer = FakeAnalyzer()
    service = _service(db_session, analyzer, queue)
    _patch_job_runner(monkeypatch, service)
    item = _create_item(service, primary_user, category)
    service.upload_image(primary_user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())

    queue.run_one(item.id)

    assert service.get_item(primary_user, item.id).analysis_status == "pending_review"


def test_only_confirmed_items_are_eligible_for_wardrobe_index(primary_user, db_session) -> None:
    category = _category(db_session)
    service = _service(db_session, FakeAnalyzer(), None)
    confirmed = _create_item(service, primary_user, category, "Confirmed dress")
    queued = _create_item(service, primary_user, category, "Queued dress")
    metadata = GarmentFashionMetadata(engine_bucket="dress", subcategory="dress", primary_color="black")

    for item_id, status in [(confirmed.id, "confirmed"), (queued.id, "queued")]:
        aggregate = service._load_or_bootstrap_aggregate(primary_user.id, item_id)
        aggregate.update({"fashion_metadata": metadata.model_dump(mode="json"), "analysis_status": status})
        service._event_store.save_aggregate(
            aggregate,
            aggregate_type=AggregateType.CLOTHING_ITEM,
            user_id=primary_user.id,
        )

    provider = CachedOutfitWardrobeProvider(
        clothing_item_repository=ClothingItemRepository(db_session),
        wardrobe_version_service=FakeWardrobeVersionService(),  # type: ignore[arg-type]
    )

    indexed_ids = {garment.item.id for garment in provider.get_index(primary_user.id).garments}
    assert indexed_ids == {confirmed.id}


def test_background_job_uses_fresh_session_after_request_session_closes(tmp_path, monkeypatch) -> None:
    session_factory = _file_session_factory(tmp_path)
    monkeypatch.setattr("app.services.clothing_analysis_jobs.SessionLocal", session_factory)
    monkeypatch.setattr("app.ai.cache.durable_erasure.session_factory", lambda: session_factory)
    _patch_runner_dependencies(monkeypatch)
    queue = CapturingQueue()
    request_db, user, category = _seed_file_db(session_factory)
    service = _service(request_db, FakeAnalyzer(), queue)

    item = _create_item(service, user, category)
    uploaded = service.upload_image(user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())
    assert uploaded.analysis_status == "queued"
    user_id = user.id
    item_id = item.id
    request_db.close()

    queue.run_one(item_id)

    verify_db = session_factory()
    try:
        verify_service = _service(verify_db, FakeAnalyzer(), None)
        updated = verify_service.get_item_by_user_id(user_id, item_id)
        assert updated.analysis_status == "pending_review"
        assert updated.fashion_metadata is not None
        assert updated.fashion_metadata.analysis_model == "test-background-vision"
    finally:
        verify_db.close()


def test_two_background_jobs_run_sequentially_with_fresh_sessions(tmp_path, monkeypatch) -> None:
    session_factory = _file_session_factory(tmp_path)
    monkeypatch.setattr("app.services.clothing_analysis_jobs.SessionLocal", session_factory)
    monkeypatch.setattr("app.ai.cache.durable_erasure.session_factory", lambda: session_factory)
    _patch_runner_dependencies(monkeypatch)
    queue = GarmentAnalysisQueue(concurrency=1)
    request_db, user, category = _seed_file_db(session_factory)
    service = _service(request_db, FakeAnalyzer(), queue)

    first = _create_item(service, user, category, "First")
    second = _create_item(service, user, category, "Second")
    service.upload_image(user, first.id, "first.jpg", "image/jpeg", _jpeg_bytes())
    service.upload_image(user, second.id, "second.jpg", "image/jpeg", _jpeg_bytes())
    user_id = user.id
    first_id = first.id
    second_id = second.id
    request_db.close()

    queue._queue.join()  # noqa: SLF001 - wait for this integration-test queue to drain

    verify_db = session_factory()
    try:
        verify_service = _service(verify_db, FakeAnalyzer(), None)
        assert verify_service.get_item_by_user_id(user_id, first_id).analysis_status == "pending_review"
        assert verify_service.get_item_by_user_id(user_id, second_id).analysis_status == "pending_review"
        assert RunnerAnalyzer.calls == 2
    finally:
        verify_db.close()


def test_first_background_failure_does_not_block_second_job(tmp_path, monkeypatch) -> None:
    session_factory = _file_session_factory(tmp_path)
    monkeypatch.setattr("app.services.clothing_analysis_jobs.SessionLocal", session_factory)
    monkeypatch.setattr("app.ai.cache.durable_erasure.session_factory", lambda: session_factory)
    _patch_runner_dependencies(monkeypatch)
    RunnerAnalyzer.fail_first = True
    queue = GarmentAnalysisQueue(concurrency=1)
    request_db, user, category = _seed_file_db(session_factory)
    service = _service(request_db, FakeAnalyzer(), queue)

    first = _create_item(service, user, category, "First")
    second = _create_item(service, user, category, "Second")
    service.upload_image(user, first.id, "first.jpg", "image/jpeg", _jpeg_bytes())
    service.upload_image(user, second.id, "second.jpg", "image/jpeg", _jpeg_bytes())
    user_id = user.id
    first_id = first.id
    second_id = second.id
    request_db.close()

    queue._queue.join()  # noqa: SLF001

    verify_db = session_factory()
    try:
        verify_service = _service(verify_db, FakeAnalyzer(), None)
        assert verify_service.get_item_by_user_id(user_id, first_id).analysis_status == "failed"
        assert verify_service.get_item_by_user_id(user_id, second_id).analysis_status == "pending_review"
    finally:
        verify_db.close()


def test_unexpected_worker_failure_marks_item_failed(tmp_path, monkeypatch) -> None:
    session_factory = _file_session_factory(tmp_path)
    monkeypatch.setattr("app.services.clothing_analysis_jobs.SessionLocal", session_factory)
    monkeypatch.setattr("app.ai.cache.durable_erasure.session_factory", lambda: session_factory)
    _patch_runner_dependencies(monkeypatch)
    monkeypatch.setattr(
        "app.services.clothing_analysis_jobs.build_vision_provider",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("provider crashed")),
    )
    queue = CapturingQueue()
    request_db, user, category = _seed_file_db(session_factory)
    service = _service(request_db, FakeAnalyzer(), queue)

    item = _create_item(service, user, category)
    service.upload_image(user, item.id, "dress.jpg", "image/jpeg", _jpeg_bytes())
    user_id = user.id
    item_id = item.id
    request_db.close()

    queue.run_one(item_id)

    verify_db = session_factory()
    try:
        verify_service = _service(verify_db, FakeAnalyzer(), None)
        updated = verify_service.get_item_by_user_id(user_id, item_id)
        assert updated.analysis_status == "failed"
        assert updated.image_path
    finally:
        verify_db.close()


def test_a_new_photo_waits_outside_tops_until_it_is_classified(primary_user, db_session) -> None:
    tops = _category(db_session, name=f"Tops {uuid4()}", slug=f"tops-{uuid4()}")
    pending = _category(db_session, name=f"Unclassified {uuid4()}", slug="unclassified")
    service = _service(db_session, FakeAnalyzer(), CapturingQueue())
    fresh = _create_item(service, primary_user, tops)
    named = _create_item(service, primary_user, tops, "Silk blouse")

    waiting = service.upload_image(primary_user, fresh.id, "dress.jpg", "image/jpeg", _jpeg_bytes())
    kept = service.upload_image(primary_user, named.id, "blouse.jpg", "image/jpeg", _jpeg_bytes())

    assert waiting.category_id == pending.id
    assert kept.category_id == tops.id
