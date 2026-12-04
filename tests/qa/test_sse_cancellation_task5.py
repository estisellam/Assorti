"""Synthetic cancellation ownership, ASGI disconnect and race regressions."""
import asyncio
from contextvars import ContextVar
from concurrent.futures import ThreadPoolExecutor
import threading
from uuid import uuid4

import httpx
import pytest

from app.ai.cancellation import (
    RequestScopedIterator, active_request, begin_request, current_cancellation, end_request,
)
from app.ai.gateway.base import LLMCompletionRequest, LLMMessage
from app.ai.gateway.exceptions import LLMCancelledError
from app.ai.gateway.ollama_gateway import OllamaGateway
from app.ai.streaming import CancellableStreamingResponse, iter_sse_bytes
from tests.ai.test_adelle_service import adelle_service as adelle_service, seeded_user_and_item as seeded_user_and_item

REQUEST = LLMCompletionRequest(messages=(LLMMessage('user','Synthetic question'),))


def test_iterator_context_survives_different_threads_without_leaking_to_caller():
    owner = uuid4()
    local = ContextVar('synthetic-local',default='parent')
    tokens, seen, closed = [], [], []
    def source():
        token=begin_request(owner);tokens.append(token);local.set('owned')
        try:
            yield b'first'
            seen.append((current_cancellation() is token,local.get()))
            yield b'second'
        finally:
            closed.append(current_cancellation() is token);end_request(token)
    iterator=RequestScopedIterator(source())
    with ThreadPoolExecutor(max_workers=1) as first, ThreadPoolExecutor(max_workers=1) as second:
        assert first.submit(next,iterator).result(1)==b'first'
        assert first.submit(current_cancellation).result(1) is None
        assert second.submit(next,iterator).result(1)==b'second'
        second.submit(iterator.close).result(1)
    assert seen==[(True,'owned')] and closed==[True]
    assert current_cancellation() is None and local.get()=='parent'
    assert active_request(owner) is None


def test_disconnect_before_first_next_never_starts_or_cancels_another_request():
    other=begin_request(uuid4())
    entered=[]
    def source():entered.append(True);yield b'never'
    iterator=RequestScopedIterator(source())
    try:
        iterator.cancel();iterator.close()
        assert list(iterator)==[] and not entered and not other.is_cancelled()
        assert current_cancellation() is other
    finally:end_request(other)


def test_old_response_close_does_not_cancel_superseding_request():
    owner=uuid4();tokens=[]
    def source():
        token=begin_request(owner,'old');tokens.append(token)
        try:yield b'first'
        finally:end_request(token)
    iterator=RequestScopedIterator(source());next(iterator)
    replacement=begin_request(owner,'new')
    try:
        iterator.close()
        assert tokens[0].is_cancelled() and not replacement.is_cancelled()
        assert active_request(owner) is replacement
    finally:end_request(replacement)


def test_closing_service_after_first_status_cleans_registration(adelle_service,seeded_user_and_item):
    from app.ai.schemas.message import MessageCreateRequest
    user,_,conversation=seeded_user_and_item
    source=adelle_service.stream_message(user,conversation.id,MessageCreateRequest(content='Synthetic styling question'))
    assert next(source).kind=='status' and active_request(conversation.id) is not None
    source.close()
    assert active_request(conversation.id) is None
    assert current_cancellation() is None


def test_framing_iterator_close_closes_inner_generator():
    from app.ai.streaming import AdelleStreamEvent
    closed=[]
    def source():
        try:yield AdelleStreamEvent(kind='status')
        finally:closed.append(True)
    frames=iter_sse_bytes(source());next(frames);frames.close()
    assert closed==[True]


@pytest.mark.asyncio
@pytest.mark.parametrize('spec', ['2.0','2.4'])
@pytest.mark.parametrize('stop', ['disconnect','task_cancel'])
async def test_asgi_disconnect_or_task_cancel_joins_queued_waiter_and_cleanup(spec,stop):
    entered=threading.Event();disconnected=asyncio.Event();closed=[];calls=[];owner=uuid4()
    client=httpx.Client(transport=httpx.MockTransport(lambda request:calls.append(True) or httpx.Response(200)))
    gateway=OllamaGateway(base_url='http://synthetic.invalid/'+str(owner),model='synthetic',
                          timeout_seconds=1,client=client)
    gateway._inference_lock.acquire()
    def source():
        token=begin_request(owner)
        try:
            yield b'first'
            entered.set()
            gateway.complete(REQUEST)
        finally:
            closed.append(True);end_request(token)
    response=CancellableStreamingResponse(source(),media_type='text/event-stream')
    messages=[]
    async def receive():
        await disconnected.wait();return {'type':'http.disconnect'}
    async def send(message):messages.append(message['type'])
    before=asyncio.all_tasks()
    task=asyncio.create_task(response({'type':'http','asgi':{'spec_version':spec}},receive,send))
    try:
        for _ in range(200):
            if entered.is_set():break
            await asyncio.sleep(0.005)
        assert entered.is_set()
        if stop=='disconnect':
            disconnected.set();await asyncio.wait_for(task,1)
        else:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):await asyncio.wait_for(task,1)
        assert closed==[True] and active_request(owner) is None and not calls
        assert response.body_iterator.ag_frame is None
        assert response._owned_iterator._closed
        assert gateway._inference_lock.locked()  # holder retains ownership
        assert not (asyncio.all_tasks()-before)
    finally:
        gateway._inference_lock.release()
        if not task.done():
            task.cancel();await asyncio.gather(task,return_exceptions=True)
        client.close()
    await asyncio.sleep(0.06)
    assert not gateway._inference_lock.locked() and not calls


@pytest.mark.asyncio
async def test_send_failure_and_success_close_generators_without_detached_tasks():
    for fail in (False,True):
        owner=uuid4();closed=[]
        def source(owner=owner, closed=closed):
            token=begin_request(owner)
            try:yield b'synthetic'
            finally:closed.append(True);end_request(token)
        response=CancellableStreamingResponse(source(),media_type='text/event-stream')
        async def receive():await asyncio.Event().wait()
        async def send(message, fail=fail):
            if fail and message['type']=='http.response.body':raise OSError('synthetic disconnect')
        before=asyncio.all_tasks()
        await asyncio.wait_for(response({'type':'http','asgi':{'spec_version':'2.4'}},receive,send),1)
        assert closed==[True] and active_request(owner) is None
        assert not (asyncio.all_tasks()-before)


@pytest.mark.parametrize('boundary', ['before_acquire','after_acquire','pre_dispatch'])
def test_request_owned_cancel_before_dispatch_releases_exactly_once(boundary,monkeypatch):
    calls=[];owner=uuid4();token_list=[]
    with httpx.Client(transport=httpx.MockTransport(lambda request:calls.append(True) or httpx.Response(200))) as client:
        gateway=OllamaGateway(base_url='http://synthetic.invalid/'+str(owner),model='synthetic',
                              timeout_seconds=1,client=client)
        class Lock:
            acquired=0;released=0
            def acquire(self,**kwargs):
                self.acquired+=1
                if boundary=='after_acquire':token_list[0].cancel()
                return True
            def release(self):self.released+=1
        lock=Lock();gateway._inference_lock=lock
        if boundary=='pre_dispatch':
            original=gateway._wait_for_inference_lock
            def wait(cancel, **kwargs):
                elapsed=original(cancel, **kwargs);token_list[0].cancel();return elapsed
            monkeypatch.setattr(gateway,'_wait_for_inference_lock',wait)
        def source():
            token=begin_request(owner);token_list.append(token)
            try:
                yield b'first'
                gateway.complete(REQUEST)
            finally:end_request(token)
        iterator=RequestScopedIterator(source());next(iterator)
        if boundary=='before_acquire':token_list[0].cancel()
        with pytest.raises(LLMCancelledError):next(iterator)
        iterator.close()
        assert not calls and active_request(owner) is None
        assert lock.released==lock.acquired==(0 if boundary=='before_acquire' else 1)


def test_disconnect_during_first_next_cleans_late_registration():
    entered, release=threading.Event(),threading.Event()
    owner=uuid4();tokens=[];closed=[]
    def source():
        entered.set();assert release.wait(2)
        token=begin_request(owner);tokens.append(token)
        try:yield b'never sent'
        finally:closed.append(True);end_request(token)
    iterator=RequestScopedIterator(source());outcomes=[]
    def advance():
        try:next(iterator)
        except StopIteration:outcomes.append('stopped')
    worker=threading.Thread(target=advance)
    try:
        worker.start();assert entered.wait(1);iterator.cancel();release.set();worker.join(1)
        assert not worker.is_alive() and outcomes==['stopped']
        assert closed==[True] and tokens[0].is_cancelled() and active_request(owner) is None
    finally:release.set();worker.join(2);iterator.close()
