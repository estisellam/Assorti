from pathlib import Path

ROOT = Path("mobile/src")


def test_chat_stop_control_is_localized_and_visible() -> None:
    screen = (ROOT / "screens/ChatScreen.tsx").read_text()
    he = (ROOT / "locales/he.json").read_text()
    en = (ROOT / "locales/en.json").read_text()
    assert 't("chat.stop")' in screen
    assert "UserCancelledError" in screen
    assert "cancelGeneration" in screen
    assert "request_id" in screen
    assert '"stop": "עצירה"' in he
    assert '"stop": "Stop"' in en
    assert '"stageDirection"' in he
    assert '"stageAssemble"' in en
    assert "QuickActionBar" in screen
    assert "composerBusy" in he


def test_stream_abort_is_user_cancelled_not_timeout() -> None:
    xhr = (ROOT / "api/sseXhr.ts").read_text()
    assert "UserCancelledError" in xhr
    assert "userAborted" in xhr
    client = (ROOT / "api/client.ts").read_text()
    assert "UserCancelledError" in client
    assert "signal?: AbortSignal" in client


def test_iphone_sse_preserves_done_return_and_does_not_overwrite() -> None:
    client = (ROOT / "api/client.ts").read_text()
    screen = (ROOT / "screens/ChatScreen.tsx").read_text()
    assert "return yield* this.streamSseWithXhr" in client
    assert "if (value) {\n              doneResponse = value;" in screen
    assert "doneResponse = value;\n            break;" not in screen
