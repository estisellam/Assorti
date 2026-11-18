"""Synthetic account erasure tests: real stores, explicit scheduling, no model calls."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event, Thread

import pytest
from app.ai.cache.account_erasure import erase_account_snapshots
from app.ai.cache.wardrobe_context_cache import WardrobeContextCache, WardrobeContextCacheKey
from app.ai.wardrobe_index.cache import WardrobeIndexCache, WardrobeIndexCacheKey
from app.ai.schemas.intent import AdelleIntent
from app.ai.schemas.wardrobe_context import WardrobeContextRequest
from app.ai.schemas.garment_metadata import GarmentFashionMetadata
from app.core.exceptions import InvalidTokenError, ConversationNotFoundError
from app.schemas.clothing_item import GarmentFashionMetadataUpdate
from app.repositories.conversation_repository import ConversationRepository
from tests.qa.test_audit_regressions import audit_services as audit_services, new_item
from tests.ai.test_adelle_service import adelle_service as adelle_service


def populate(c, adelle):
    item = new_item(c)
    c.service.update_fashion_metadata(c.user, item.id, GarmentFashionMetadataUpdate(
        fashion_metadata=GarmentFashionMetadata(engine_bucket='top', primary_color='red')))
    provider = adelle._outfit_wardrobe_provider
    builder = adelle._wardrobe_context_builder
    cache = WardrobeContextCache()
    builder._wardrobe_context_cache = cache
    request = WardrobeContextRequest(authenticated_user_id=c.user.id, intent=AdelleIntent.OUTFIT_RECOMMENDATION)
    index = provider.get_index(c.user.id)
    context = builder.build(request)
    return provider, builder, cache, request, index, context


def test_populated_caches_all_versions_purged_and_late_publication_rejected(audit_services, adelle_service):
    c = audit_services
    provider, builder, cache, request, index, context = populate(c, adelle_service)
    owner = c.user.id
    keys = [WardrobeIndexCacheKey(owner, v) for v in ('old', index.version_token)]
    context_key = WardrobeContextCacheKey(owner, request.intent, 'old', None, None, None)
    for key in keys:
        provider._cache.set(key, index)
    cache.set(context_key, context)
    other_key = WardrobeIndexCacheKey(c.other.id, 'other')
    other_context_key = WardrobeContextCacheKey(c.other.id, request.intent, 'other', None, None, None)
    other_index = provider.get_index(c.other.id)
    other_context = builder.build(request.model_copy(update={'authenticated_user_id': c.other.id}))
    provider._cache.set(other_key, other_index)
    cache.set(other_context_key, other_context)
    c.auth.delete_account(c.user)
    for key in keys:
        assert provider._cache.get(key) is None
        provider._cache.set(key, index)  # delayed task returning after deletion
        assert key not in provider._cache._entries
    cache.set(context_key, context)
    assert cache.get(context_key) is None
    assert not any(key.user_id == owner for key in cache._entries)
    assert provider._cache.get(other_key) is other_index
    assert cache.get(other_context_key) is not None
    # clear/new cache cannot reset monotonic erasure state.
    provider._cache.clear()
    cache.clear()
    new_cache = WardrobeIndexCache()
    new_cache.set(keys[0], index)
    assert new_cache.get(keys[0]) is None and not new_cache._entries
    with pytest.raises(InvalidTokenError):
        provider.get_index(owner)
    with pytest.raises(InvalidTokenError):
        builder.build(request)
    assert provider.get_index(c.other.id).user_id == c.other.id


@pytest.mark.parametrize('kind', ['index_cached', 'index_fresh', 'context_cached', 'context_fresh'])
def test_inflight_snapshot_read_cannot_return_or_repopulate_after_deletion(audit_services, adelle_service, kind):
    c = audit_services
    provider, builder, cache, request, index, _ = populate(c, adelle_service)
    owner = c.user.id
    started, release = Event(), Event()
    results, errors = [], []
    if kind.startswith('index'):
        if kind.endswith('fresh'):
            provider._cache.clear()
        original = provider._get_index
        def paused(user_id):
            value = original(user_id)
            started.set()
            assert release.wait(3)
            # Try to publish a stale computed snapshot after the erase fence.
            provider._cache.set(WardrobeIndexCacheKey(owner, 'late'), value)
            return value
        provider._get_index = paused
        read = lambda: provider.get_index(owner)
    else:
        if kind.endswith('fresh'):
            cache.clear()
        original = builder._build
        def paused(req):
            value = original(req)
            started.set()
            assert release.wait(3)
            cache.set(WardrobeContextCacheKey(owner, req.intent, 'late', None, None, None), value)
            return value
        builder._build = paused
        read = lambda: builder.build(request)
    # SQLite session is handed off sequentially: the worker finishes DB work
    # before signalling, then main deletes, then worker checks only the fence.
    def worker():
        try:
            results.append(read())
        except Exception as error:
            errors.append(error)
    thread = Thread(target=worker)
    thread.start()
    assert started.wait(3)
    try:
        c.auth.delete_account(c.user)
    finally:
        release.set()
        thread.join(3)
    assert not thread.is_alive() and not results
    assert len(errors) == 1 and isinstance(errors[0], InvalidTokenError)
    assert not any(key.user_id == owner for key in provider._cache._entries)
    assert not any(key.user_id == owner for key in cache._entries)


def test_cache_read_write_erasure_race_is_atomic_and_other_account_unchanged(primary_user, secondary_user):
    from app.ai.wardrobe_index.schemas import WardrobeIndex
    cache = WardrobeIndexCache()
    owner, other = primary_user.id, secondary_user.id
    key, other_key = WardrobeIndexCacheKey(owner, 'v'), WardrobeIndexCacheKey(other, 'v')
    value = WardrobeIndex(owner, 'v', (), 0)
    other_value = WardrobeIndex(other, 'v', (), 0)
    cache.set(key, value)
    cache.set(other_key, other_value)
    start = Event()
    def reads():
        assert start.wait(3)
        for _ in range(100):
            cache.get(key)
            cache.set(key, value)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(reads) for _ in range(8)]
        start.set()
        erase_account_snapshots(owner)
        for future in futures:
            future.result(timeout=3)
    assert key not in cache._entries and cache.get(key) is None
    assert cache.get(other_key) is other_value


def test_erasure_purges_generation_snapshots_wakes_waiters_and_cancels_tasks(audit_services):
    from app.ai.generation_once import acquire_generation, publish_generation, wait_for_generation
    from app.ai.cancellation import begin_request, active_request, end_request, RequestCancelledError
    c = audit_services
    own = ConversationRepository(c.db).create(c.user.id, 'Synthetic')
    other = ConversationRepository(c.db).create(c.other.id, 'Other synthetic')
    claim = acquire_generation(own.id, 'synthetic-request')
    other_claim = acquire_generation(other.id, 'synthetic-request')
    publish_generation(claim, {'snapshot': 'synthetic private wardrobe'})
    publish_generation(other_claim, {'snapshot': 'other'})
    task = begin_request(own.id)
    owner_conversation = own.id
    c.auth.delete_account(c.user)
    assert active_request(owner_conversation) is None and task.is_cancelled()
    assert claim.slot.response is None
    publish_generation(claim, {'snapshot': 'late private wardrobe'})
    assert claim.slot.response is None
    assert wait_for_generation(claim, timeout=0) is None
    assert wait_for_generation(other_claim, timeout=0) == {'snapshot': 'other'}
    with pytest.raises(ConversationNotFoundError):
        acquire_generation(owner_conversation, 'different-request')
    with pytest.raises(RequestCancelledError):
        begin_request(owner_conversation)
    end_request(task)


def test_failed_deletion_remains_fenced_and_retry_succeeds(audit_services, adelle_service, monkeypatch):
    import app.utils.clothing_item_image_storage as storage
    c = audit_services
    provider, _, _, _, _, _ = populate(c, adelle_service)
    owner = c.user.id
    original = storage.delete_user_image_files
    monkeypatch.setattr(storage, 'delete_user_image_files', lambda _: (_ for _ in ()).throw(OSError('synthetic failure')))
    with pytest.raises(OSError):
        c.auth.delete_account(c.user)
    with pytest.raises(InvalidTokenError):
        provider.get_index(owner)
    monkeypatch.setattr(storage, 'delete_user_image_files', original)
    c.auth.delete_account(c.user)
    with pytest.raises(InvalidTokenError):
        provider.get_index(owner)


@pytest.mark.parametrize('kind', ['index', 'context'])
def test_db_owner_check_evicts_snapshot_when_local_deletion_notification_was_missed(audit_services, adelle_service, monkeypatch, kind):
    """Simulate a deletion committed by another process, without a local fence."""
    import app.ai.cache.account_erasure as erasure
    c = audit_services
    provider, builder, cache, request, index, _ = populate(c, adelle_service)
    owner = c.user.id
    index_key = WardrobeIndexCacheKey(owner, index.version_token)
    from weakref import WeakSet
    # Miss only local eviction; the authoritative deletion transaction still runs.
    registered = erasure._caches
    monkeypatch.setattr(erasure, '_caches', WeakSet())
    c.auth.delete_account(c.user)
    monkeypatch.setattr(erasure, '_caches', registered)
    assert provider._cache.get(index_key) is None  # durable fence works without local notification
    with pytest.raises(InvalidTokenError):
        if kind == 'index':
            provider.get_index(owner)
        else:
            builder.build(request)
    assert provider._cache.get(index_key) is None
    assert not any(key.user_id == owner for key in cache._entries)


def test_delayed_nonstream_chat_result_is_not_returned_after_erasure(audit_services, adelle_service, monkeypatch):
    from app.ai.schemas.message import MessageCreateRequest
    c = audit_services
    conversation = ConversationRepository(c.db).create(c.user.id, 'Synthetic')
    owner = c.user.id
    conversation_id = conversation.id
    def late_result(_pipeline):
        c.auth.delete_account(c.user)
        return {'private': 'synthetic delayed wardrobe'}
    monkeypatch.setattr(adelle_service, '_consume_pipeline_result', late_result)
    with pytest.raises(InvalidTokenError):
        adelle_service.send_message(c.user, conversation_id, MessageCreateRequest(content='Synthetic'))
    from app.ai.cache.account_erasure import require_snapshot_access
    with pytest.raises(InvalidTokenError):
        require_snapshot_access(owner)


def test_rag_snapshots_erased_from_memory_and_json_and_delayed_index_rejected(audit_services, adelle_service, tmp_path):
    import json
    from app.ai.rag.vector_store import LocalVectorStore
    from app.ai.rag.document_ingester import KnowledgeDocumentIngester
    from app.ai.style_knowledge.provider import StyleKnowledgeProvider
    from app.ai.rag.schemas import IndexedDocument, RagCollection
    from unittest.mock import Mock
    c = audit_services
    _, _, _, _, _, context = populate(c, adelle_service)
    owner = c.user.id
    path = tmp_path / 'synthetic-rag.json'
    store = LocalVectorStore(storage_path=path)
    other = LocalVectorStore()
    ingester = KnowledgeDocumentIngester(style_knowledge_provider=StyleKnowledgeProvider(),
        embedding_service=Mock(embed=lambda _: (1.0,)), vector_store=store)
    private = IndexedDocument(id='synthetic-private', collection=RagCollection.WARDROBE_METADATA,
        user_id=owner, text='Synthetic wardrobe', embedding=(1.0,))
    public = private.model_copy(update={'id': 'synthetic-public', 'user_id': None, 'collection': RagCollection.FASHION_GUIDES})
    foreign = private.model_copy(update={'id': 'synthetic-other', 'user_id': c.other.id})
    ingester.index_user_context(user_id=owner, wardrobe_context=context)
    store.upsert([private, public, foreign])
    other.upsert([private])
    c.auth.delete_account(c.user)
    assert owner not in ingester._user_index_versions
    assert store.get_document(private.id) is None and other.get_document(private.id) is None
    assert not any(document.user_id == owner for document in store._documents.values())
    assert not any(row.get('user_id') == str(owner) for row in json.loads(path.read_text()))
    store.upsert([private])
    assert store.get_document(private.id) is None
    assert store.search(query_embedding=(1.0,), top_k=5,
        allowed_collections=frozenset([RagCollection.WARDROBE_METADATA]), user_id=owner) == []
    assert store.search_lexical(query='Synthetic', top_k=5,
        allowed_collections=frozenset([RagCollection.WARDROBE_METADATA]), user_id=owner) == []
    assert store.get_document(public.id) is not None
    assert store.get_document(foreign.id) is not None
    with pytest.raises(InvalidTokenError):
        ingester.index_user_context(user_id=owner, wardrobe_context=context)
    # A new store loading a stale historical copy cannot expose a locally fenced owner.
    stale = tmp_path / 'synthetic-stale.json'
    stale.write_text(json.dumps([private.model_dump(mode='json')]))
    assert LocalVectorStore(storage_path=stale).get_document(private.id) is None


def test_rag_cleanup_failure_remains_durably_fenced_and_retryable(audit_services, adelle_service, monkeypatch):
    from app.ai.rag.vector_store import LocalVectorStore
    from app.ai.rag.schemas import IndexedDocument, RagCollection
    import app.utils.clothing_item_image_storage as storage
    from app.models.account_lifecycle import AccountLifecycle
    from app.repositories.user_repository import UserRepository
    c = audit_services
    provider, _, context_cache, _, index, _ = populate(c, adelle_service)
    owner = c.user.id
    store = LocalVectorStore()
    store.upsert([IndexedDocument(id='synthetic-failure', collection=RagCollection.WARDROBE_METADATA,
        user_id=owner, text='Synthetic')])
    original = storage.delete_user_image_files
    def fail(_):
        raise OSError('synthetic disk failure')
    monkeypatch.setattr(storage, 'delete_user_image_files', fail)
    with pytest.raises(OSError):
        c.auth.delete_account(c.user)
    assert store.get_document('synthetic-failure') is None
    assert not any(key.user_id == owner for key in context_cache._entries)
    assert provider._cache.get(WardrobeIndexCacheKey(owner, index.version_token)) is None
    assert UserRepository(c.db).exists_by_id(owner)
    c.db.expire_all()
    assert c.db.get(AccountLifecycle, owner).state == 'erasing'
    monkeypatch.setattr(storage, 'delete_user_image_files', original)
    c.auth.delete_account(c.user)
    assert c.db.get(AccountLifecycle, owner).state == 'deleted'


def test_inflight_rag_embedding_cannot_repopulate_after_deletion(audit_services, adelle_service, monkeypatch):
    from unittest.mock import Mock
    from app.ai.rag.vector_store import LocalVectorStore
    from app.ai.rag.document_ingester import KnowledgeDocumentIngester
    from app.ai.style_knowledge.provider import StyleKnowledgeProvider
    c = audit_services
    _, _, _, _, _, context = populate(c, adelle_service)
    owner = c.user.id
    store = LocalVectorStore()
    ingester = KnowledgeDocumentIngester(style_knowledge_provider=StyleKnowledgeProvider(),
        embedding_service=Mock(), vector_store=store)
    def finish_after_deletion(documents):
        c.auth.delete_account(c.user)
        return [document.model_copy(update={'embedding': (1.0,)}) for document in documents]
    monkeypatch.setattr(ingester, '_embed_documents', finish_after_deletion)
    with pytest.raises(InvalidTokenError):
        ingester.index_user_context(user_id=owner, wardrobe_context=context)
    assert owner not in ingester._user_index_versions
    assert not any(document.user_id == owner for document in store._documents.values())
