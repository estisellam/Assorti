"""Cleanup policy for Add Clothing: never DELETE after HTTP 2xx upload."""


def should_delete_temporary_item(*, created_id: str | None, upload_http_ok: bool, stage: str) -> bool:
    if not created_id:
        return False
    cleanup_issued = False
    if cleanup_issued:
        return False
    if upload_http_ok:
        return False
    return stage in {"create", "upload_transport"}


def cleanup_sequence(*, upload_http_ok: bool, stage: str, attempts: int) -> int:
    cleanup_issued = False
    deletes = 0
    for _ in range(attempts):
        should_delete = (
            bool("abc")
            and not cleanup_issued
            and not upload_http_ok
            and stage in {"create", "upload_transport"}
        )
        if should_delete:
            cleanup_issued = True
            deletes += 1
    return deletes


def test_create_fail_nothing_to_clean() -> None:
    assert should_delete_temporary_item(created_id=None, upload_http_ok=False, stage="create") is False


def test_transport_fail_deletes_temp_item() -> None:
    assert (
        should_delete_temporary_item(created_id="abc", upload_http_ok=False, stage="upload_transport")
        is True
    )


def test_http_200_then_parse_or_review_fail_does_not_delete() -> None:
    for stage in ("upload_http_ok", "response_parsed", "review_state", "upload_transport"):
        assert (
            should_delete_temporary_item(created_id="abc", upload_http_ok=True, stage=stage) is False
        )


def test_pending_review_success_does_not_delete() -> None:
    assert (
        should_delete_temporary_item(created_id="abc", upload_http_ok=True, stage="review_state")
        is False
    )


def test_post_200_parse_navigation_or_state_failure_zero_deletes() -> None:
    assert cleanup_sequence(upload_http_ok=True, stage="response_parsed", attempts=2) == 0
    assert cleanup_sequence(upload_http_ok=True, stage="review_state", attempts=2) == 0


def test_component_unmount_after_success_zero_deletes() -> None:
    assert cleanup_sequence(upload_http_ok=True, stage="review_state", attempts=1) == 0


def test_genuine_upload_failure_exactly_one_cleanup_delete() -> None:
    assert cleanup_sequence(upload_http_ok=False, stage="upload_transport", attempts=2) == 1
