"""Bounded mocked concurrency probes. No Ollama server or network calls."""
import asyncio
import threading
import time
from uuid import uuid4

import httpx
import pytest

from app.ai.gateway.base import LLMCompletionRequest, LLMMessage
from app.ai.gateway.exceptions import LLMTimeoutError
from app.ai.gateway.ollama_gateway import OllamaGateway

_CREATED = []


@pytest.fixture(autouse=True)
def close_test_clients():
    yield
    for value in _CREATED:
        value._client.close()
    _CREATED.clear()


REQUEST = LLMCompletionRequest(messages=(LLMMessage('user', 'synthetic garment question'),))


def gateway(client=None, async_client=None, base_url=None, wait=0.04):
    value = OllamaGateway(base_url=base_url or 'http://synthetic.invalid/'+str(uuid4()),
        model='synthetic-model', timeout_seconds=1, client=client, async_client=async_client)
    # Set the configured value directly so this reproduces against pre-fix code.
    value._lock_wait_timeout_seconds = wait
    _CREATED.append(value)
    return value


def test_contended_complete_has_bounded_wait_and_no_late_request():
    calls = []
    client = httpx.Client(transport=httpx.MockTransport(
        lambda request: (calls.append(True) or httpx.Response(200, json={'message':{'content':'synthetic'}}))))
    value = gateway(client)
    value._inference_lock.acquire()
    outcomes = []
    def waiter():
        try:
            outcomes.append(value.complete(REQUEST))
        except Exception as error:
            outcomes.append(error)
    worker = threading.Thread(target=waiter)
    try:
        worker.start();worker.join(timeout=0.3)
        finished_without_release = not worker.is_alive()
        assert finished_without_release, 'Waiter exceeded the configured bound while lock remained held'
        assert len(outcomes) == 1 and isinstance(outcomes[0], LLMTimeoutError)
        assert not calls
    finally:
        value._inference_lock.release()
        worker.join(timeout=2)
        client.close()
    assert not worker.is_alive()
    assert not calls
    assert not value._inference_lock.locked()


@pytest.mark.asyncio
async def test_cancelled_async_waiter_never_acquires_lock_later():
    tasks_before = asyncio.all_tasks()
    calls = []
    async def handler(request):
        calls.append(True)
        return httpx.Response(200, text='{"message":{"content":"synthetic"},"done":true}\n')
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        value = gateway(async_client=client, wait=1)
        value._inference_lock.acquire()
        async def consume():
            return [part async for part in value.stream_chat(REQUEST)]
        task = asyncio.create_task(consume())
        try:
            await asyncio.sleep(0.02)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            value._inference_lock.release()
            await asyncio.sleep(0.15)
            assert not value._inference_lock.locked(), 'Cancelled waiter acquired an orphaned lock'
            assert not calls
            assert not (asyncio.all_tasks() - tasks_before)
        finally:
            if value._inference_lock.locked():
                value._inference_lock.release()
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


def invoke(value, mode):
    if mode == 'complete':
        return value.complete(REQUEST)
    if mode == 'vision':
        return value.complete_with_image(REQUEST, image_base64='synthetic-image')
    return ''.join(value.stream(REQUEST))


def response():
    return httpx.Response(200, json={'message': {'content': 'synthetic'}, 'done': True})


@pytest.mark.parametrize('first_mode,second_mode', [
    ('complete','complete'), ('complete','stream'), ('vision','complete'), ('stream','vision'),
])
def test_serialization_across_gateway_instances(first_mode, second_mode):
    import json
    entered, release = threading.Event(), threading.Event()
    calls, outcomes = [], []
    def handler(request):
        calls.append(True)
        if len(calls) == 1:
            entered.set();assert release.wait(2)
        if json.loads(request.content)['stream']:
            return httpx.Response(200, text='{"message":{"content":"synthetic"},"done":true}\n')
        return response()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        first = gateway(client, wait=1)
        second = gateway(client, base_url=first._base_url, wait=1)
        assert first._inference_lock is second._inference_lock
        def run(value, mode):
            try:outcomes.append(invoke(value, mode))
            except BaseException as error:outcomes.append(error)
        a = threading.Thread(target=run, args=(first, first_mode))
        b = threading.Thread(target=run, args=(second, second_mode))
        try:
            a.start();assert entered.wait(1);b.start()
            time.sleep(0.03);assert len(calls) == 1
        finally:
            release.set();a.join(2);b.join(2)
        assert not a.is_alive() and not b.is_alive()
        assert outcomes == ['synthetic','synthetic']
        assert len(calls) == 2 and not first._inference_lock.locked()


@pytest.mark.parametrize('mode', ['complete','stream','vision'])
def test_cancelled_sync_waiter_never_sends_after_release(mode):
    from app.ai.cancellation import begin_request, end_request
    from app.ai.gateway.exceptions import LLMCancelledError
    ready = threading.Event()
    tokens, outcomes, calls = [], [], []
    with httpx.Client(transport=httpx.MockTransport(lambda request: calls.append(True) or response())) as client:
        value = gateway(client, wait=1)
        value._inference_lock.acquire()
        def run():
            token = begin_request(uuid4());tokens.append(token);ready.set()
            try:invoke(value, mode)
            except BaseException as error:outcomes.append(error)
            finally:end_request(token)
        worker = threading.Thread(target=run)
        try:
            worker.start();assert ready.wait(1)
            started = time.perf_counter();tokens[0].cancel()
            worker.join(0.3)
            assert not worker.is_alive()
            assert time.perf_counter()-started < 0.3
            assert len(outcomes) == 1 and isinstance(outcomes[0], LLMCancelledError)
            assert not calls
        finally:
            value._inference_lock.release();worker.join(2)
        assert not calls and not value._inference_lock.locked()


@pytest.mark.parametrize('mode', ['complete','stream','vision'])
@pytest.mark.parametrize('boundary', ['deadline','cancellation'])
def test_acquisition_boundary_rechecks_and_releases_once(mode, boundary, monkeypatch):
    from types import SimpleNamespace
    from app.ai.cancellation import begin_request, end_request
    from app.ai.gateway.exceptions import LLMCancelledError, LLMLockTimeoutError
    import app.ai.gateway.ollama_gateway as module
    now, calls = [0.0], []
    token = begin_request(uuid4())
    class BoundaryLock:
        releases = 0
        def acquire(self, **kwargs):
            if boundary == 'deadline':now[0] = 0.04
            else:token.cancel()
            return True
        def release(self):self.releases += 1
    with httpx.Client(transport=httpx.MockTransport(lambda request: calls.append(True) or response())) as client:
        value = gateway(client)
        lock = BoundaryLock();value._inference_lock = lock
        monkeypatch.setattr(module, 'time', SimpleNamespace(perf_counter=lambda:now[0]))
        try:
            with pytest.raises(LLMLockTimeoutError if boundary == 'deadline' else LLMCancelledError):
                invoke(value, mode)
            assert lock.releases == 1 and not calls
        finally:end_request(token)


@pytest.mark.parametrize('mode', ['complete','stream','vision'])
@pytest.mark.parametrize('failure', ['timeout','http_error'])
def test_active_failure_releases_lock_for_next_request(mode, failure):
    from app.ai.gateway.exceptions import LLMResponseError
    calls = []
    def handler(request):
        calls.append(True)
        if len(calls) == 1:
            if failure == 'timeout':raise httpx.ReadTimeout('synthetic-only')
            return httpx.Response(500)
        return response()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        value = gateway(client)
        with pytest.raises(LLMTimeoutError if failure == 'timeout' else LLMResponseError):
            invoke(value, mode)
        assert not value._inference_lock.locked()
        assert value.complete(REQUEST) == 'synthetic'
        assert len(calls) == 2 and not value._inference_lock.locked()


@pytest.mark.asyncio
async def test_async_timeout_and_pipeline_cancellation_have_no_late_request():
    from app.ai.cancellation import begin_request, end_request
    from app.ai.gateway.exceptions import LLMCancelledError, LLMLockTimeoutError
    calls = []
    async def handler(request):calls.append(True);return response()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        value = gateway(async_client=client)
        value._inference_lock.acquire()
        try:
            with pytest.raises(LLMLockTimeoutError):
                await asyncio.wait_for(anext(value.stream_chat(REQUEST)), 0.3)
            token = begin_request(uuid4())
            try:
                task = asyncio.create_task(anext(value.stream_chat(REQUEST)))
                await asyncio.sleep(0.01);token.cancel()
                with pytest.raises(LLMCancelledError):await asyncio.wait_for(task, 0.3)
                assert task.done()
            finally:end_request(token)
        finally:value._inference_lock.release()
        await asyncio.sleep(0.1)
        assert not calls and not value._inference_lock.locked()


@pytest.mark.asyncio
async def test_async_post_acquire_deadline_releases_without_dispatch(monkeypatch):
    from types import SimpleNamespace
    import app.ai.gateway.ollama_gateway as module
    from app.ai.gateway.exceptions import LLMLockTimeoutError
    now, calls = [0.0], []
    class Lock:
        releases = 0
        def acquire(self, **kwargs):now[0] = 0.04;return True
        def release(self):self.releases += 1
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request:calls.append(True) or response())) as client:
        value = gateway(async_client=client);lock = Lock();value._inference_lock = lock
        monkeypatch.setattr(module,'time',SimpleNamespace(perf_counter=lambda:now[0]))
        with pytest.raises(LLMLockTimeoutError):await anext(value.stream_chat(REQUEST))
        assert lock.releases == 1 and not calls


@pytest.mark.asyncio
@pytest.mark.parametrize('alias', [False,True])
async def test_async_active_task_cancel_or_generator_close_releases(alias):
    first, closed = asyncio.Event(), asyncio.Event()
    class Body(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield b'{"message":{"content":"synthetic"}}\n'
            first.set();await asyncio.Event().wait()
        async def aclose(self):closed.set()
    async def handler(request):return httpx.Response(200,stream=Body())
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        value = gateway(async_client=client)
        stream = value.stream_completion(REQUEST) if alias else value.stream_chat(REQUEST)
        assert await anext(stream) == 'synthetic'
        if alias:
            await stream.aclose()
        else:
            task = asyncio.create_task(anext(stream));await asyncio.wait_for(first.wait(),1)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):await task
        assert closed.is_set() and not value._inference_lock.locked()
        assert not client.is_closed  # injected client remains caller-owned


@pytest.mark.parametrize('mode', ['complete','stream'])
def test_active_sync_cancel_closes_response_and_joins_watcher(mode):
    from app.ai.cancellation import begin_request, end_request
    from app.ai.gateway.exceptions import LLMCancelledError
    entered, closed = threading.Event(), threading.Event()
    outcomes, tokens = [], []
    class Body(httpx.SyncByteStream):
        def __iter__(self):
            yield b'{"message":{"content":"synthetic"}}\n'
            entered.set();assert closed.wait(2)
        def close(self):closed.set()
    with httpx.Client(transport=httpx.MockTransport(lambda request:httpx.Response(200,stream=Body()))) as client:
        value = gateway(client)
        def run():
            token = begin_request(uuid4());tokens.append(token)
            try:invoke(value,mode)
            except BaseException as error:outcomes.append(error)
            finally:end_request(token)
        worker=threading.Thread(target=run)
        try:
            worker.start();assert entered.wait(1);tokens[0].cancel();worker.join(1)
            assert not worker.is_alive() and closed.is_set()
            assert len(outcomes)==1 and isinstance(outcomes[0],LLMCancelledError)
            assert not value._inference_lock.locked()
            assert not any(t.name=='ollama-cancel-watch' and t.is_alive() for t in threading.enumerate())
        finally:closed.set();worker.join(2)


def test_config_and_factory_validate_lock_budget(monkeypatch):
    from app.config.settings import Settings
    from app.ai.gateway.ollama_gateway import build_ollama_gateway
    from pydantic import ValidationError
    monkeypatch.delenv('OLLAMA_LOCK_WAIT_TIMEOUT_SECONDS', raising=False)
    assert Settings(_env_file=None).ollama_lock_wait_timeout_seconds == 30
    monkeypatch.setenv('OLLAMA_LOCK_WAIT_TIMEOUT_SECONDS','0.125')
    assert Settings(_env_file=None).ollama_lock_wait_timeout_seconds == 0.125
    for invalid in (0,-1,301,float('nan'),float('inf')):
        with pytest.raises(ValidationError):Settings(_env_file=None,ollama_lock_wait_timeout_seconds=invalid)
        with pytest.raises(ValueError):OllamaGateway(base_url='synthetic',model='test',timeout_seconds=1,
                                                   lock_wait_timeout_seconds=invalid)
    value=build_ollama_gateway(base_url='http://synthetic.invalid/config',model='test',timeout_seconds=1,
                               lock_wait_timeout_seconds=0.125)
    assert value._lock_wait_timeout_seconds==0.125
    value._client.close()


from tests.ai.test_adelle_service import adelle_service as adelle_service, seeded_user_and_item as seeded_user_and_item


@pytest.mark.parametrize('cancel_waiter', [False,True])
def test_adele_sse_wait_terminates_and_cleans_registry(adelle_service, seeded_user_and_item,
                                                    monkeypatch, cancel_waiter):
    from app.ai.cancellation import cancel_conversation_request, active_request
    from app.ai.schemas.message import MessageCreateRequest
    from app.ai.streaming import iter_sse_bytes
    calls, output, errors = [], [], []
    started = threading.Event()
    user, _, conversation = seeded_user_and_item
    with httpx.Client(transport=httpx.MockTransport(lambda request:calls.append(True) or response())) as client:
        value = gateway(client,wait=1 if cancel_waiter else 0.04)
        value._inference_lock.acquire()
        def pipeline(**kwargs):
            started.set()
            yield from value.stream(REQUEST)
        monkeypatch.setattr(adelle_service,'_send_message_orchestration',pipeline)
        request_id='synthetic-'+str(uuid4())
        def consume():
            try:
                output.extend(iter_sse_bytes(adelle_service.stream_message(user,conversation.id,
                    MessageCreateRequest(content='How should I style neutral colors?',request_id=request_id))))
            except BaseException as error:errors.append(error)
        worker=threading.Thread(target=consume)
        try:
            worker.start();assert started.wait(1)
            if cancel_waiter:assert cancel_conversation_request(conversation.id,request_id)
            worker.join(1)
            assert not worker.is_alive() and not errors
            body=b''.join(output)
            assert b'event: status' in body
            if cancel_waiter:
                assert b'event: cancelled' in body and b'event: done' not in body
            else:
                assert b'event: done' in body and b'event: cancelled' not in body
            assert active_request(conversation.id) is None
            assert not calls and value._inference_lock.locked()
        finally:value._inference_lock.release();worker.join(2)
        assert not calls


def test_http_lock_timeout_is_safe_actionable_and_vision_diagnostics_are_precise():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.core.exceptions import AppError
    from app.core.exception_handlers import app_error_handler
    calls=[]
    with httpx.Client(transport=httpx.MockTransport(lambda request:calls.append(True) or response())) as client:
        value=gateway(client)
        value._inference_lock.acquire()
        app=FastAPI();app.add_exception_handler(AppError,app_error_handler)
        @app.get('/synthetic-chat')
        def chat():return value.complete(REQUEST)
        try:
            with TestClient(app) as test_client:
                result=test_client.get('/synthetic-chat')
            assert result.status_code==504
            assert result.json()['error']['code']=='LLM_TIMEOUT_ERROR'
            assert 'try again' in result.json()['error']['message'].lower()
            assert result.json()['error']['details']=={}
            timing={}
            with pytest.raises(LLMTimeoutError):
                value.complete_with_image(REQUEST,image_base64='synthetic-image',timing=timing)
            assert timing['failure_category']=='lock_timeout' and timing['timeout_stage']=='lock_wait'
            assert timing.get('upstream_http_status') is None and not calls
        finally:value._inference_lock.release()


@pytest.mark.asyncio
async def test_async_timeout_creates_no_owned_client_or_executor_job(monkeypatch):
    value=gateway()
    value._inference_lock.acquire()
    async def forbidden(*args,**kwargs):pytest.fail('Blocking executor acquisition forbidden')
    monkeypatch.setattr(asyncio,'to_thread',forbidden)
    def client_forbidden(*args,**kwargs):pytest.fail('Client created for timed-out waiter')
    monkeypatch.setattr(httpx,'AsyncClient',client_forbidden)
    try:
        with pytest.raises(LLMTimeoutError):await asyncio.wait_for(anext(value.stream_chat(REQUEST)),0.3)
    finally:value._inference_lock.release();value._client.close()


@pytest.mark.asyncio
async def test_sync_complete_excludes_async_stream_on_same_url():
    entered,release=threading.Event(),threading.Event()
    calls=[]
    def sync_handler(request):
        calls.append('sync');entered.set();assert release.wait(2);return response()
    async def async_handler(request):
        calls.append('async');return httpx.Response(200,text='{"message":{"content":"synthetic"},"done":true}\n')
    with httpx.Client(transport=httpx.MockTransport(sync_handler)) as sync_client:
        async with httpx.AsyncClient(transport=httpx.MockTransport(async_handler)) as async_client:
            first=gateway(sync_client,wait=1)
            second=gateway(async_client=async_client,base_url=first._base_url,wait=1)
            errors=[]
            def run():
                try:first.complete(REQUEST)
                except BaseException as error:errors.append(error)
            worker=threading.Thread(target=run);worker.start()
            try:
                assert entered.wait(1)
                async def consume():return [part async for part in second.stream_chat(REQUEST)]
                task=asyncio.create_task(consume())
                await asyncio.sleep(0.03);assert calls==['sync']
                release.set()
                assert await asyncio.wait_for(task,1)==['synthetic']
                worker.join(1)
                assert not errors and not worker.is_alive()
                assert calls==['sync','async'] and not first._inference_lock.locked()
            finally:
                release.set();worker.join(2)
                if 'task' in locals() and not task.done():
                    task.cancel();await asyncio.gather(task,return_exceptions=True)
                second._client.close()


@pytest.mark.asyncio
@pytest.mark.parametrize('fail', [False,True])
async def test_owned_async_client_is_closed_after_active_success_or_failure(monkeypatch, fail):
    from app.ai.gateway.exceptions import LLMResponseError
    owned=httpx.AsyncClient(transport=httpx.MockTransport(lambda request:
        httpx.Response(500) if fail else httpx.Response(200,text='{"message":{"content":"synthetic"},"done":true}\n')))
    value=gateway()
    created=[]
    def factory(**kwargs):created.append(True);return owned
    monkeypatch.setattr(httpx,'AsyncClient',factory)
    try:
        if fail:
            with pytest.raises(LLMResponseError):await anext(value.stream_chat(REQUEST))
        else:assert [part async for part in value.stream_chat(REQUEST)]==['synthetic']
        assert owned.is_closed and len(created)==1 and not value._inference_lock.locked()
    finally:
        await owned.aclose();value._client.close()


def test_vision_cancel_during_http_discards_result_and_releases_lock():
    from app.ai.cancellation import begin_request, end_request
    from app.ai.gateway.exceptions import LLMCancelledError
    entered, release=threading.Event(),threading.Event()
    tokens, outcomes, calls=[],[],[]
    def handler(request):
        calls.append(True);entered.set();assert release.wait(2);return response()
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        value=gateway(client)
        def run():
            token=begin_request(uuid4());tokens.append(token)
            try:outcomes.append(invoke(value,'vision'))
            except BaseException as error:outcomes.append(error)
            finally:end_request(token)
        worker=threading.Thread(target=run)
        try:
            worker.start();assert entered.wait(1);tokens[0].cancel();release.set();worker.join(1)
            assert not worker.is_alive()
            assert len(outcomes)==1 and isinstance(outcomes[0],LLMCancelledError)
            assert not value._inference_lock.locked() and len(calls)==1
        finally:release.set();worker.join(2)


def test_configured_budget_reaches_request_and_background_factories(monkeypatch, db_session):
    from unittest.mock import Mock
    from app.core import dependencies
    from app.services import clothing_analysis_jobs as jobs
    from app.config.settings import settings
    captured=[]
    def factory(**kwargs):captured.append(kwargs);return Mock()
    monkeypatch.setattr(settings,'ollama_lock_wait_timeout_seconds',0.25)
    monkeypatch.setattr(dependencies,'build_ollama_gateway',factory)
    monkeypatch.setattr(jobs,'build_ollama_gateway',factory)
    dependencies.get_ollama_gateway()
    jobs._build_clothing_service(db_session)
    assert len(captured)==2
    assert all(kwargs['lock_wait_timeout_seconds']==0.25 for kwargs in captured)


def test_active_sse_cancel_drains_and_releases_gateway(adelle_service, seeded_user_and_item, monkeypatch):
    from app.ai.cancellation import cancel_conversation_request, active_request
    from app.ai.schemas.message import MessageCreateRequest
    from app.ai.streaming import iter_sse_bytes
    calls=[]
    entered, closed = threading.Event(), threading.Event()

    class Body(httpx.SyncByteStream):
        def __iter__(self):
            yield b'{"message":{"content":"synthetic"},"done":false}\n'
            entered.set()
            assert closed.wait(2)
            yield b'{"done":true}\n'

        def close(self):
            closed.set()

    with httpx.Client(transport=httpx.MockTransport(
            lambda request: calls.append(True) or httpx.Response(200, stream=Body()))) as client:
        value=gateway(client)
        def pipeline(**kwargs):yield from value.stream(REQUEST)
        monkeypatch.setattr(adelle_service,'_send_message_orchestration',pipeline)
        user,_,conversation=seeded_user_and_item
        source=iter_sse_bytes(adelle_service.stream_message(user,conversation.id,
            MessageCreateRequest(content='How should I style neutral colors?',request_id='synthetic-active')))
        try:
            assert b'event: status' in next(source)
            assert b'event: token' in next(source)
            assert entered.wait(1)
            assert value._inference_lock.locked()
            assert cancel_conversation_request(conversation.id,'synthetic-active')
            assert b'event: cancelled' in b''.join(source)
            assert not value._inference_lock.locked()
            assert active_request(conversation.id) is None and len(calls)==1
            assert not any(t.name=='ollama-cancel-watch' and t.is_alive() for t in threading.enumerate())
            assert not any(t.name=='ollama-stream' and t.is_alive() for t in threading.enumerate())
        finally:
            closed.set()
            source.close()


def test_live_holder_is_waited_out_past_configured_budget():
    """A healthy in-flight call must not fail the next caller at the short admission budget."""
    entered, release = threading.Event(), threading.Event()
    calls = []

    def handler(request):
        calls.append(True)
        if len(calls) == 1:
            entered.set()
            assert release.wait(2)
        return response()

    outcomes: list[object] = []

    def run():
        try:
            outcomes.append(value.complete(REQUEST))
        except Exception as error:
            outcomes.append(error)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        value = gateway(client, wait=0.05)
        holder = threading.Thread(target=run)
        waiter = threading.Thread(target=run)
        try:
            holder.start()
            assert entered.wait(1)
            waiter.start()
            time.sleep(0.2)
            assert waiter.is_alive()
            release.set()
            holder.join(2)
            waiter.join(2)
        finally:
            release.set()
            holder.join(2)
            waiter.join(2)
        assert not holder.is_alive() and not waiter.is_alive()
        assert outcomes == ['synthetic', 'synthetic']
        assert not value._inference_lock.locked()


def test_cancel_during_extended_wait_never_calls_ollama():
    from app.ai.cancellation import begin_request, end_request
    from app.ai.gateway.exceptions import LLMCancelledError

    entered, release = threading.Event(), threading.Event()
    calls = []

    def handler(request):
        calls.append(True)
        entered.set()
        assert release.wait(2)
        return response()

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        value = gateway(client, wait=0.05)
        holder = threading.Thread(target=value.complete, args=(REQUEST,))
        outcome: list[BaseException] = []
        tokens = []
        ready = threading.Event()

        def wait_for_lock():
            token = begin_request(uuid4())
            tokens.append(token)
            ready.set()
            try:
                value.complete(REQUEST)
            except BaseException as error:
                outcome.append(error)
            finally:
                end_request(token)

        waiter = threading.Thread(target=wait_for_lock)
        try:
            holder.start()
            assert entered.wait(1)
            waiter.start()
            assert ready.wait(1)
            time.sleep(0.05)
            assert waiter.is_alive()
            started = time.perf_counter()
            tokens[0].cancel()
            waiter.join(0.5)
            assert not waiter.is_alive()
            assert time.perf_counter() - started < 0.5
            assert len(outcome) == 1 and isinstance(outcome[0], LLMCancelledError)
            assert calls == [True]
        finally:
            release.set()
            holder.join(2)
            waiter.join(2)
        assert not value._inference_lock.locked()


def test_dead_owner_thread_releases_abandoned_lock():
    import app.ai.gateway.ollama_gateway as module

    with httpx.Client(transport=httpx.MockTransport(lambda request: response())) as client:
        value = gateway(client, wait=0.2)

        def leak():
            value._inference_lock.acquire()
            module._record_holder(value._inference_lock, purpose="vision", hold_seconds=30)

        owner = threading.Thread(target=leak)
        owner.start()
        owner.join(1)
        assert not owner.is_alive()
        assert value._inference_lock.locked()
        assert value.complete(REQUEST) == 'synthetic'
        assert not value._inference_lock.locked()


def test_stream_http_stays_on_one_thread_when_the_consumer_hops():
    idents = []
    second_waiting = threading.Event()

    class Body(httpx.SyncByteStream):
        def __iter__(self):
            idents.append(threading.get_ident())
            yield b'{"message":{"content":"a"}}\n'
            assert second_waiting.wait(2)
            idents.append(threading.get_ident())
            yield b'{"message":{"content":"b"},"done":true}\n'

        def close(self):
            second_waiting.set()

    with httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, stream=Body()))) as client:
        value = gateway(client)
        generated = value.stream(REQUEST)
        tokens: list[str] = []
        try:
            first = threading.Thread(target=lambda: tokens.append(next(generated)))
            first.start()
            first.join(2)
            assert tokens == ['a']
            second = threading.Thread(target=lambda: tokens.append(next(generated)))
            second.start()
            time.sleep(0.05)
            assert second.is_alive()
            second_waiting.set()
            second.join(2)
            assert tokens == ['a', 'b']
            assert list(generated) == []
        finally:
            second_waiting.set()
            generated.close()
        assert idents[0] == idents[1]
        assert idents[0] != second.ident
        assert not value._inference_lock.locked()


def test_closing_stream_releases_lock_while_response_is_blocked():
    entered, closed = threading.Event(), threading.Event()

    class Body(httpx.SyncByteStream):
        def __iter__(self):
            yield b'{"message":{"content":"synthetic"}}\n'
            entered.set()
            assert closed.wait(2)

        def close(self):
            closed.set()

    with httpx.Client(transport=httpx.MockTransport(
            lambda request: httpx.Response(200, stream=Body()))) as client:
        value = gateway(client)
        generated = value.stream(REQUEST)
        try:
            assert next(generated) == 'synthetic'
            assert entered.wait(1)
            assert value._inference_lock.locked()
        finally:
            generated.close()
            closed.set()
        assert closed.is_set()
        assert not value._inference_lock.locked()
        assert not any(thread.name == 'ollama-stream' and thread.is_alive() for thread in threading.enumerate())


def test_lock_timeout_log_includes_wait_and_purpose(caplog):
    import logging

    with httpx.Client(transport=httpx.MockTransport(lambda request: response())) as client:
        value = gateway(client, wait=0.04)
        value._inference_lock.acquire()
        try:
            with caplog.at_level(logging.INFO, logger='app.ai.gateway.ollama_gateway'):
                from app.ai.gateway.exceptions import LLMLockTimeoutError
                with pytest.raises(LLMLockTimeoutError):
                    value.complete(REQUEST)
            assert 'ollama_request_timeout stage=lock_wait' in caplog.text
            assert 'waited_ms=' in caplog.text
            assert 'purpose=unspecified' in caplog.text
            assert 'holder_purpose=none' in caplog.text
        finally:
            if value._inference_lock.locked():
                value._inference_lock.release()


def test_embedding_waits_behind_chat_on_the_shared_lock(monkeypatch):
    from app.ai.rag.embedding_service import OllamaEmbeddingService
    from app.config.settings import settings

    monkeypatch.setattr(settings, 'ollama_lock_wait_timeout_seconds', 0.05)
    calls = []
    entered, release = threading.Event(), threading.Event()

    def handler(request):
        if request.url.path.endswith('/api/embeddings'):
            calls.append('embed')
            return httpx.Response(200, json={'embedding': [0.25]})
        calls.append('chat')
        entered.set()
        assert release.wait(2)
        return response()

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        value = gateway(client, wait=1)
        embedder = OllamaEmbeddingService(
            base_url=value._base_url,
            model='synthetic-model',
            timeout_seconds=1,
            client=client,
        )
        holder = threading.Thread(target=value.complete, args=(REQUEST,))
        embed_result: list[object] = []

        def embed():
            try:
                embed_result.append(embedder.embed('synthetic garment note'))
            except Exception as error:
                embed_result.append(error)

        embedded = threading.Thread(target=embed)
        try:
            holder.start()
            assert entered.wait(1)
            embedded.start()
            time.sleep(0.12)
            assert calls == ['chat']
            release.set()
            holder.join(2)
            embedded.join(2)
        finally:
            release.set()
            holder.join(2)
            embedded.join(2)
        assert calls == ['chat', 'embed']
        assert embed_result == [(0.25,)]
        assert not value._inference_lock.locked()
