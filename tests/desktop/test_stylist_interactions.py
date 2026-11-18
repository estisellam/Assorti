"""Qt interaction tests for the Adèle stylist module."""

from __future__ import annotations

import os
from unittest.mock import Mock

import pytest

from modules.stylist.dto import QuickActionSpec, StylistViewState
from modules.stylist.presenter import StylistPresenter
from modules.stylist.quick_actions import QUICK_ACTIONS

requires_qt_display = pytest.mark.skipif(
    os.environ.get("ASSORTI_RUN_QT_GUI") != "1",
    reason="Set ASSORTI_RUN_QT_GUI=1 to run Qt widget interaction tests.",
)


@requires_qt_display
def test_composer_stays_enabled_without_active_conversation() -> None:
    """Composer controls stay interactive before the first conversation exists."""
    from PySide6.QtWidgets import QApplication
    from modules.stylist.view import StylistView

    app = QApplication.instance() or QApplication([])
    view = StylistView()
    view.render_state(StylistViewState())

    assert view._message_input.isEnabled()
    assert view._send_button.isEnabled()
    assert not view._message_input.isReadOnly()


@requires_qt_display
def test_render_state_only_disables_composer_while_sending() -> None:
    """Sending state disables the composer but loading flags do not."""
    from PySide6.QtWidgets import QApplication
    from modules.stylist.view import StylistView

    app = QApplication.instance() or QApplication([])
    view = StylistView()
    state = StylistViewState(is_sending=True)
    view.render_state(state)

    assert not view._message_input.isEnabled()
    assert not view._send_button.isEnabled()


@requires_qt_display
def test_view_emits_message_send_requested() -> None:
    """Send action emits the message signal with trimmed text."""
    from PySide6.QtWidgets import QApplication
    from modules.stylist.view import StylistView

    app = QApplication.instance() or QApplication([])
    view = StylistView()
    received: list[str] = []
    view.message_send_requested.connect(received.append)

    view._message_input.setText("  Evening outfit idea  ")
    view._emit_send()

    assert received == ["Evening outfit idea"]


@requires_qt_display
def test_view_emits_quick_action_requested() -> None:
    """Quick actions emit the typed quick-action payload."""
    from PySide6.QtWidgets import QApplication
    from modules.stylist.view import StylistView

    app = QApplication.instance() or QApplication([])
    view = StylistView()
    received: list[QuickActionSpec] = []
    view.quick_action_requested.connect(received.append)

    action = QUICK_ACTIONS[0]
    view._handle_quick_action(action.action_id)

    assert received == [action]


def test_presenter_send_message_queues_create_conversation() -> None:
    """First free-form message creates a conversation before sending."""
    view = Mock()
    model = Mock()
    presenter = StylistPresenter.__new__(StylistPresenter)
    presenter.view = view
    presenter.model = model
    presenter._state = StylistViewState()
    presenter._threads = []
    presenter._workers = []
    presenter._creating_conversation = False
    presenter._pending_send = None
    presenter._render = Mock()
    presenter.create_conversation = Mock()
    presenter._send_payload = Mock()

    presenter.send_message("Help me dress for work")

    presenter.create_conversation.assert_called_once()
    assert presenter._pending_send == {"content": "Help me dress for work"}
    presenter._send_payload.assert_not_called()


def test_presenter_quick_action_sets_pending_before_create() -> None:
    """Quick actions store pending payload before conversation creation."""
    view = Mock()
    model = Mock()
    presenter = StylistPresenter.__new__(StylistPresenter)
    presenter.view = view
    presenter.model = model
    presenter._state = StylistViewState()
    presenter._threads = []
    presenter._workers = []
    presenter._creating_conversation = False
    presenter._pending_send = None
    presenter._render = Mock()
    presenter.create_conversation = Mock()
    presenter._dispatch_quick_action = Mock()
    action = QUICK_ACTIONS[0]

    presenter.send_quick_action(action)

    assert presenter._pending_send == {"quick_action": action}
    presenter.create_conversation.assert_called_once()
    presenter._dispatch_quick_action.assert_not_called()


def test_create_conversation_skipped_while_already_pending() -> None:
    """Only one create-conversation task runs at a time."""
    view = Mock()
    model = Mock()
    presenter = StylistPresenter.__new__(StylistPresenter)
    presenter.view = view
    presenter.model = model
    presenter._state = StylistViewState()
    presenter._threads = []
    presenter._workers = []
    presenter._creating_conversation = True
    presenter._pending_send = None
    presenter._run_task = Mock()

    presenter.create_conversation()

    presenter._run_task.assert_not_called()


def test_run_task_executes_worker_operation(qapp) -> None:
    """Worker callables run after thread.start when worker refs are retained."""
    import time

    from PySide6.QtCore import QCoreApplication, QEvent, QObject

    app = qapp
    results: list[str] = []

    view = QObject()
    model = Mock()
    presenter = StylistPresenter.__new__(StylistPresenter)
    presenter.view = view
    presenter.model = model
    presenter._state = StylistViewState()
    presenter._threads = []
    presenter._workers = []
    presenter._creating_conversation = False
    presenter._pending_send = None
    presenter._render = Mock()

    presenter._thread_host = QObject(view)
    presenter._task_finishers = []

    def operation() -> str:
        results.append("ran")
        return "ok"

    presenter._run_task(
        operation=operation,
        on_success=lambda value: results.append(f"success:{value}"),
        task_name="test_operation",
    )

    deadline = time.time() + 2.0
    while presenter._threads and time.time() < deadline:
        app.processEvents()
        time.sleep(0.01)

    assert results == ["ran", "success:ok"]
    # Drain release_task and deferred deletions while the synthetic view/host
    # still exist, rather than delivering them during the next test.
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    view.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
