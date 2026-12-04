"""Unit tests for the Ollama gateway."""

import json
from unittest.mock import Mock

import httpx
import pytest

from app.ai.gateway.base import LLMCompletionRequest, LLMMessage
from app.ai.gateway.exceptions import (
    LLMCancelledError,
    LLMConnectionError,
    LLMResponseError,
    LLMTimeoutError,
)
from app.ai.gateway.ollama_gateway import OllamaGateway, ollama_http_timeout


def test_resolve_local_ollama_base_url_rewrites_docker_hosts() -> None:
    """Docker Compose hostnames are rewritten to the local dev endpoint."""
    from app.config.settings import resolve_local_ollama_base_url

    assert resolve_local_ollama_base_url("http://ollama:11434") == "http://localhost:11434"
    assert (
        resolve_local_ollama_base_url("http://host.docker.internal:11434")
        == "http://localhost:11434"
    )
    assert resolve_local_ollama_base_url("127.0.0.1:11434") == "http://127.0.0.1:11434"


def test_ollama_base_url_defaults_local_and_keeps_remote_vps(monkeypatch: pytest.MonkeyPatch) -> None:
    """Unset uses localhost. An explicit VPS URL is not rewritten and needs no API key."""
    from app.config.settings import Settings, resolve_local_ollama_base_url

    assert resolve_local_ollama_base_url(None) == "http://localhost:11434"
    assert resolve_local_ollama_base_url("") == "http://localhost:11434"
    assert resolve_local_ollama_base_url("http://203.0.113.10:11434") == "http://203.0.113.10:11434"
    assert (
        resolve_local_ollama_base_url("http://ollama.example.invalid:11434")
        == "http://ollama.example.invalid:11434"
    )

    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.delenv("OLLAMA_HOST", raising=False)
    monkeypatch.setenv("ENVIRONMENT", "development")
    unset = Settings(_env_file=None)
    assert unset.ollama_base_url == "http://localhost:11434"

    monkeypatch.setenv("OLLAMA_BASE_URL", "http://203.0.113.10:11434")
    remote = Settings(_env_file=None)
    assert remote.ollama_base_url == "http://203.0.113.10:11434"


def test_ollama_http_timeout_uses_short_connect() -> None:
    """Local Ollama should fail fast on connect while allowing long generation reads."""
    timeout = ollama_http_timeout(120)
    assert timeout.connect == 10.0
    assert timeout.read == 180.0


def test_ollama_gateway_returns_assistant_content() -> None:
    """A successful Ollama response returns assistant message content."""
    client = Mock(spec=httpx.Client)
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {
        "message": {"role": "assistant", "content": "Try your navy blazer."}
    }
    client.post.return_value = response

    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )
    request = LLMCompletionRequest(
        messages=(LLMMessage(role="user", content="What should I wear?"),),
    )

    content = gateway.complete(request)

    assert content == "Try your navy blazer."
    assert gateway.last_call is not None
    assert gateway.last_call["model"] == "llama3.2"
    assert gateway.last_call["prompt_chars"] > 0
    client.post.assert_called_once()
    call_kwargs = client.post.call_args.kwargs
    assert call_kwargs["json"]["model"] == "llama3.2"
    assert call_kwargs["json"]["stream"] is False
    assert call_kwargs["json"]["keep_alive"] == "10m"
    assert call_kwargs["json"]["format"] == "json"
    assert call_kwargs["json"]["options"]["num_ctx"] == 8192


def test_ollama_gateway_uses_json_schema_when_provided() -> None:
    client = Mock(spec=httpx.Client)
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"message": {"role": "assistant", "content": "{\"candidate_id\":\"C1\"}"}}
    client.post.return_value = response
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )
    schema = {"type": "object", "properties": {"candidate_id": {"type": "string"}}}
    gateway.complete(
        LLMCompletionRequest(
            messages=(LLMMessage(role="user", content="pick"),),
            json_schema=schema,
            purpose="fashion_select",
            num_ctx=1024,
        )
    )
    payload = client.post.call_args.kwargs["json"]
    assert payload["format"] == schema
    assert payload["options"]["num_ctx"] == 1024


def test_ollama_gateway_raises_on_timeout() -> None:
    """Timeout errors are translated to LLMTimeoutError."""
    client = Mock(spec=httpx.Client)
    client.post.side_effect = httpx.TimeoutException("timed out")
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )

    with pytest.raises(LLMTimeoutError):
        gateway.complete(
            LLMCompletionRequest(
                messages=(LLMMessage(role="user", content="Hello"),),
            )
        )
    assert gateway._inference_lock.acquire(blocking=False)
    gateway._inference_lock.release()


def test_ollama_gateway_maps_connect_timeout_to_connection_error() -> None:
    """A failed connect to local Ollama is a connectivity error, not a generation timeout."""
    client = Mock(spec=httpx.Client)
    client.post.side_effect = httpx.ConnectTimeout("connect timed out")
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )

    with pytest.raises(LLMConnectionError):
        gateway.complete(
            LLMCompletionRequest(
                messages=(LLMMessage(role="user", content="Hello"),),
            )
        )


def test_ollama_gateway_raises_on_connection_error() -> None:
    """Connection failures are translated to LLMConnectionError."""
    client = Mock(spec=httpx.Client)
    client.post.side_effect = httpx.ConnectError("connection refused")
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )

    with pytest.raises(LLMConnectionError):
        gateway.complete(
            LLMCompletionRequest(
                messages=(LLMMessage(role="user", content="Hello"),),
            )
        )


def test_ollama_gateway_raises_on_invalid_response() -> None:
    """Invalid Ollama payloads raise LLMResponseError."""
    client = Mock(spec=httpx.Client)
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"message": {"role": "assistant", "content": "  "}}
    client.post.return_value = response
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )

    with pytest.raises(LLMResponseError):
        gateway.complete(
            LLMCompletionRequest(
                messages=(LLMMessage(role="user", content="Hello"),),
            )
        )


def _stream_request() -> LLMCompletionRequest:
    return LLMCompletionRequest(
        messages=(LLMMessage(role="user", content="Hello"),),
    )


def _ndjson_stream_response() -> httpx.Response:
    body = (
        b'{"message":{"role":"assistant","content":"Hel"},"done":false}\n'
        b'{"message":{"role":"assistant","content":"lo"},"done":true}\n'
    )
    return httpx.Response(200, content=body)


def test_ollama_gateway_stream_yields_token_deltas() -> None:
    """Synchronous stream() yields NDJSON token pieces from Ollama."""
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["json"] = json.loads(request.content)
        return _ndjson_stream_response()

    transport = httpx.MockTransport(handler)
    client = httpx.Client(transport=transport)
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )

    tokens = list(gateway.stream(_stream_request()))

    assert tokens == ["Hel", "lo"]
    payload = captured["json"]
    assert isinstance(payload, dict)
    assert payload["stream"] is True
    assert payload["keep_alive"] == "10m"


@pytest.mark.asyncio
async def test_ollama_gateway_stream_chat_uses_async_client() -> None:
    """stream_chat / stream_completion yield tokens via httpx.AsyncClient."""
    transport = httpx.MockTransport(lambda request: _ndjson_stream_response())
    async_client = httpx.AsyncClient(transport=transport)
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=httpx.Client(transport=transport),
        async_client=async_client,
    )

    chat_tokens = [token async for token in gateway.stream_chat(_stream_request())]
    completion_tokens = [
        token async for token in gateway.stream_completion(_stream_request())
    ]

    assert chat_tokens == ["Hel", "lo"]
    assert completion_tokens == ["Hel", "lo"]
    await async_client.aclose()


@pytest.mark.asyncio
async def test_async_stream_chat_uses_shared_inference_lock() -> None:
    import threading
    import time

    transport = httpx.MockTransport(lambda request: _ndjson_stream_response())
    async_client = httpx.AsyncClient(transport=transport)
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        async_client=async_client,
    )
    held = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        gateway._inference_lock.acquire()
        held.set()
        release.wait(timeout=5)
        gateway._inference_lock.release()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert held.wait(timeout=2)
    started = time.perf_counter()

    async def release_later() -> None:
        await asyncio.sleep(0.15)
        release.set()

    import asyncio

    releaser = asyncio.create_task(release_later())
    tokens = [token async for token in gateway.stream_chat(_stream_request())]
    await releaser
    holder.join(timeout=3)
    await async_client.aclose()

    assert tokens == ["Hel", "lo"]
    assert (time.perf_counter() - started) >= 0.15


def test_warmup_ollama_posts_keep_alive_ping(monkeypatch: pytest.MonkeyPatch) -> None:
    """Startup warmup loads the model with a tiny kept-alive completion."""
    from app.ai.gateway.ollama_gateway import warmup_ollama

    captured: dict[str, object] = {}

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

    class DummyClient:
        def __init__(self, *args: object, **kwargs: object) -> None:
            return None

        def __enter__(self) -> "DummyClient":
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def post(self, url: str, json: dict[str, object]) -> DummyResponse:
            captured["url"] = url
            captured["json"] = json
            return DummyResponse()

    monkeypatch.setattr("app.ai.gateway.ollama_gateway.httpx.Client", DummyClient)

    assert warmup_ollama(base_url="http://127.0.0.1:11434", model="llama3.2") is True
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
    payload = captured["json"]
    assert isinstance(payload, dict)
    assert payload["keep_alive"] == "10m"
    assert payload["options"]["num_predict"] == 1
    assert payload["stream"] is False


def test_ollama_gateway_maps_http_500_to_response_error() -> None:
    client = Mock(spec=httpx.Client)
    response = Mock()
    response.status_code = 500
    request = httpx.Request("POST", "http://127.0.0.1:11434/api/chat")
    client.post.side_effect = httpx.HTTPStatusError(
        "server error",
        request=request,
        response=httpx.Response(500, request=request, text='{"error":"mllama"}'),
    )
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2-vision",
        timeout_seconds=60,
        client=client,
    )
    with pytest.raises(LLMResponseError) as caught:
        gateway.complete_with_image(
            LLMCompletionRequest(messages=(LLMMessage(role="user", content="x"),)),
            image_base64="abc",
            model="llama3.2-vision",
        )
    assert "HTTP 500" in str(caught.value)


def test_ollama_vision_uses_shared_inference_lock() -> None:
    import threading
    import time

    client = Mock(spec=httpx.Client)
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"message": {"role": "assistant", "content": '{"category":"dress"}'}}
    client.post.return_value = response
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )
    held = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        gateway._inference_lock.acquire()
        held.set()
        release.wait(timeout=5)
        gateway._inference_lock.release()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert held.wait(timeout=2)

    result: dict[str, object] = {}

    def run_vision() -> None:
        timing: dict[str, object] = {}
        result["content"] = gateway.complete_with_image(
            LLMCompletionRequest(messages=(LLMMessage(role="user", content="analyze"),)),
            image_base64="abc",
            model="qwen3-vl:2b-instruct",
            timing=timing,
        )
        result["timing"] = timing

    worker = threading.Thread(target=run_vision)
    started = time.perf_counter()
    worker.start()
    time.sleep(0.15)
    assert client.post.call_count == 0
    release.set()
    worker.join(timeout=3)
    holder.join(timeout=3)

    assert result["content"] == '{"category":"dress"}'
    assert client.post.call_count == 1
    timing = result["timing"]
    assert isinstance(timing, dict)
    assert int(timing["ollama_queue_wait_ms"]) >= 100
    assert (time.perf_counter() - started) >= 0.15


def test_ollama_gateway_instances_share_lock_for_same_base_url() -> None:
    import threading
    import time

    client = Mock(spec=httpx.Client)
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"message": {"role": "assistant", "content": "ok"}}
    client.post.return_value = response
    base_url = "http://127.0.0.1:11434/shared-lock-test"
    first = OllamaGateway(
        base_url=base_url,
        model="llama3.2",
        timeout_seconds=60,
        client=Mock(spec=httpx.Client),
    )
    second = OllamaGateway(
        base_url=base_url,
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )
    held = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        first._inference_lock.acquire()
        held.set()
        release.wait(timeout=5)
        first._inference_lock.release()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert held.wait(timeout=2)

    result: dict[str, object] = {}

    def run_second() -> None:
        result["content"] = second.complete(
            LLMCompletionRequest(messages=(LLMMessage(role="user", content="Hello"),))
        )

    worker = threading.Thread(target=run_second)
    worker.start()
    time.sleep(0.15)
    assert client.post.call_count == 0
    release.set()
    worker.join(timeout=3)
    holder.join(timeout=3)

    assert result["content"] == "ok"
    assert client.post.call_count == 1
    assert second.last_call is not None
    assert int(second.last_call["queue_wait_ms"]) >= 100


def test_ollama_vision_wait_can_be_cancelled() -> None:
    import threading
    import time
    from uuid import uuid4

    from app.ai.cancellation import begin_request, cancel_conversation_request, end_request

    client = Mock(spec=httpx.Client)
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )
    held = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        gateway._inference_lock.acquire()
        held.set()
        release.wait(timeout=5)
        gateway._inference_lock.release()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert held.wait(timeout=2)
    conversation_id = uuid4()
    token = begin_request(conversation_id, "vision")

    def cancel_later() -> None:
        time.sleep(0.2)
        cancel_conversation_request(conversation_id, "vision")

    try:
        threading.Thread(target=cancel_later, daemon=True).start()
        with pytest.raises(LLMCancelledError):
            gateway.complete_with_image(
                LLMCompletionRequest(messages=(LLMMessage(role="user", content="analyze"),)),
                image_base64="abc",
                model="qwen3-vl:2b-instruct",
            )
        assert client.post.call_count == 0
    finally:
        release.set()
        holder.join(timeout=3)
        end_request(token)


def test_extract_content_prefers_message_content_over_thinking() -> None:
    payload = {
        "message": {
            "role": "assistant",
            "content": '{"bucket":"top"}',
            "thinking": '{"bucket":"shoe"}',
        }
    }
    assert OllamaGateway._extract_content(payload) == '{"bucket":"top"}'


def test_extract_content_does_not_use_thinking() -> None:
    payload = {"message": {"role": "assistant", "content": "", "thinking": '{"bucket":"top"}'}}
    with pytest.raises(LLMResponseError):
        OllamaGateway._extract_content(payload)
    with pytest.raises(LLMResponseError):
        OllamaGateway._extract_vision_content(payload)


def test_stream_cancel_during_lock_wait_never_calls_ollama() -> None:
    import threading
    import time
    from uuid import uuid4

    from app.ai.cancellation import begin_request, cancel_conversation_request, end_request
    from app.ai.gateway.base import LLMCompletionRequest, LLMMessage

    client = Mock(spec=httpx.Client)
    gateway = OllamaGateway(
        base_url="http://127.0.0.1:11434",
        model="llama3.2",
        timeout_seconds=60,
        client=client,
    )
    held = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        gateway._inference_lock.acquire()
        held.set()
        release.wait(timeout=5)
        gateway._inference_lock.release()

    holder = threading.Thread(target=hold_lock)
    holder.start()
    assert held.wait(timeout=2)
    conversation_id = uuid4()
    token = begin_request(conversation_id, "queued")

    def cancel_later() -> None:
        time.sleep(0.2)
        cancel_conversation_request(conversation_id, "queued")

    try:
        threading.Thread(target=cancel_later, daemon=True).start()
        with pytest.raises(LLMCancelledError):
            list(
                gateway.stream(
                    LLMCompletionRequest(
                        messages=(LLMMessage(role="user", content="hello"),),
                    )
                )
            )
        assert client.stream.call_count == 0
    finally:
        release.set()
        holder.join(timeout=3)
        end_request(token)


@pytest.mark.parametrize('content,category', [('', 'empty_content'), ('{"bucket":', 'truncated_json')])
def test_vision_diagnostics_preserve_completion_and_tokens(content, category):
    client = Mock(spec=httpx.Client)
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {
        'message': {'content': content}, 'done': True, 'done_reason': 'length',
        'eval_count': 160, 'eval_duration': 1000000,
    }
    client.post.return_value = response
    gateway = OllamaGateway(base_url='http://127.0.0.1:11434', model='test',
                            timeout_seconds=60, client=client)
    timing = {}
    request = LLMCompletionRequest(messages=(LLMMessage(role='user', content='analyze'),))
    if content:
        assert gateway.complete_with_image(request, image_base64='synthetic', timing=timing) == content
    else:
        with pytest.raises(LLMResponseError):
            gateway.complete_with_image(request, image_base64='synthetic', timing=timing)
    assert timing['parse_failure_category'] == category
    assert timing['ollama_eval_count'] == 160
    assert timing['ollama_done_reason'] == 'length'
    assert timing['raw_response_chars'] == len(content)


def test_vision_request_disables_thinking() -> None:
    client = Mock(spec=httpx.Client)
    response = Mock()
    response.raise_for_status.return_value = None
    response.status_code = 200
    response.content = b'{}'
    response.json.return_value = {
        'message': {'content': '{"bucket":"top"}'},
        'done': True,
        'done_reason': 'stop',
    }
    client.post.return_value = response
    gateway = OllamaGateway(
        base_url='http://127.0.0.1:11434',
        model='qwen3-vl:2b-instruct',
        timeout_seconds=60,
        client=client,
    )
    gateway.complete_with_image(
        LLMCompletionRequest(messages=(LLMMessage(role='user', content='analyze'),)),
        image_base64='synthetic',
    )
    assert client.post.call_args.kwargs['json']['think'] is False


def test_deleting_a_garment_stops_the_vision_call() -> None:
    import threading

    from app.services.garment_analysis_queue import (
        analysis_cancel_event,
        bind_analysis_cancel,
        clear_analysis_cancel,
    )

    key = 'clothing-analysis:stop-me'
    started = threading.Event()
    released = threading.Event()

    class ClosingClient:
        def post(self, *args, **kwargs):  # noqa: ANN002, ANN003
            started.set()
            assert released.wait(2)
            raise httpx.RemoteProtocolError('connection closed')

        def close(self) -> None:
            released.set()

    gateway = OllamaGateway(
        base_url='http://127.0.0.1:11434',
        model='qwen3-vl:2b-instruct',
        timeout_seconds=60,
        client=ClosingClient(),
    )
    bind_analysis_cancel(key)

    def cancel() -> None:
        assert started.wait(2)
        analysis_cancel_event(key).set()

    threading.Thread(target=cancel, daemon=True).start()
    try:
        with pytest.raises(LLMCancelledError):
            gateway.complete_with_image(
                LLMCompletionRequest(messages=(LLMMessage(role='user', content='analyze'),)),
                image_base64='synthetic',
            )
    finally:
        released.set()
        clear_analysis_cancel(key)
