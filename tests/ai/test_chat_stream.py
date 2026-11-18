"""Tests for Adèle SSE chat streaming helpers and route wiring."""

from fastapi.routing import APIRoute

from app.ai.streaming import (
    AdelleStreamEvent,
    extract_assistant_message_prefix,
    format_sse,
    iter_sse_bytes,
)


def test_format_sse_emits_token_and_status_frames() -> None:
    """SSE frames use event/data pairs expected by text/event-stream clients."""
    token = format_sse(AdelleStreamEvent(kind="token", text="Hello"))
    status = format_sse(AdelleStreamEvent(kind="status", text="composing"))

    assert token.startswith(b"event: token\n")
    assert b'"text": "Hello"' in token
    assert token.endswith(b"\n\n")
    assert status.startswith(b"event: status\n")
    assert b'"stage": "composing"' in status


def test_iter_sse_bytes_preserves_event_order() -> None:
    events = iter(
        [
            AdelleStreamEvent(kind="status", text="composing"),
            AdelleStreamEvent(kind="token", text="Hi"),
        ]
    )
    frames = list(iter_sse_bytes(events))
    assert len(frames) == 2
    assert frames[0].startswith(b"event: status\n")
    assert frames[1].startswith(b"event: token\n")


def test_extract_assistant_message_prefix_from_partial_json() -> None:
    """Streaming captions are pulled from an incomplete assistant_message string."""
    partial = '{"assistant_message": "I\'d go with this lo'
    assert extract_assistant_message_prefix(partial) == "I'd go with this lo"
    complete = '{"assistant_message": "Done.", "recommended_item_ids": []}'
    assert extract_assistant_message_prefix(complete) == "Done."
    assert extract_assistant_message_prefix("{") == ""


def _api_routes(app) -> list[APIRoute]:
    routes: list[APIRoute] = []
    for entry in app.routes:
        if isinstance(entry, APIRoute):
            routes.append(entry)
            continue
        nested_router = getattr(entry, "original_router", None)
        if nested_router is None:
            continue
        for route in nested_router.routes:
            if isinstance(route, APIRoute):
                routes.append(route)
    return routes


def test_chat_stream_route_is_registered_as_sse() -> None:
    """The streaming chat endpoint sits beside send_message and returns SSE."""
    from app.main import app

    routes = _api_routes(app)
    stream_routes = [route for route in routes if route.path.endswith("/chat/stream")]
    message_routes = [route for route in routes if route.path.endswith("/messages")]
    assert stream_routes
    assert message_routes
    assert stream_routes[0].methods == {"POST"}
    assert "POST" in message_routes[0].methods
    varnames = set(stream_routes[0].endpoint.__code__.co_varnames)
    assert "command_dispatcher" in varnames
