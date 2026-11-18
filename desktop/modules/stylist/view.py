"""Adèle stylist desktop view."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from modules.stylist.chat_scroll import ChatScrollArea
from modules.stylist.conversation_titles import display_conversation_title
from modules.stylist.dto import StylistViewState
from modules.stylist.presentation import wants_detailed_explanation
from modules.stylist.quick_actions import QUICK_ACTIONS_BY_ID
from modules.stylist.widgets import (
    ChatMessageRow,
    MessageBubble,
    WelcomeStudioWidget,
)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QMessageBox,
)
from shared.base import BaseView
from shared.locale import format_english_short_date
from shared.widgets import ErrorBanner, SecondaryButton
from shared.widgets.line_icon import LineIcon

STYLIST_QSS_PATH = Path(__file__).with_name("stylist.qss")

logger = logging.getLogger(__name__)


def _format_conversation_date(value: str) -> str:
    """Format an ISO timestamp for sidebar display."""
    return format_english_short_date(value)


class _ConversationRow(QFrame):
    """Clickable conversation history row with hover rename and delete."""

    selected = Signal(str)
    delete_requested = Signal(str)
    rename_requested = Signal(str, str)

    def __init__(self, conversation_id: str) -> None:
        super().__init__()
        self._conversation_id = conversation_id
        self.setObjectName("conversationRow")
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 10, 12)
        layout.setSpacing(8)

        copy = QVBoxLayout()
        copy.setSpacing(2)
        self._title_label = QLabel()
        self._title_label.setObjectName("conversationRowTitle")
        self._title_label.setWordWrap(True)
        self._title_edit = QLineEdit()
        self._title_edit.setObjectName("conversationRowTitleEdit")
        self._title_edit.hide()
        self._title_edit.returnPressed.connect(self._commit_rename)
        self._meta_label = QLabel()
        self._meta_label.setObjectName("conversationRowMeta")
        self._status_label = QLabel()
        self._status_label.setObjectName("conversationRowStatus")
        self._status_label.hide()
        for label in (self._title_label, self._meta_label, self._status_label):
            label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        copy.addWidget(self._title_label)
        copy.addWidget(self._title_edit)
        copy.addWidget(self._meta_label)
        copy.addWidget(self._status_label)
        layout.addLayout(copy, stretch=1)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self._rename_button = QToolButton()
        self._rename_button.setObjectName("conversationRenameButton")
        self._rename_button.setAccessibleName("Rename conversation")
        self._rename_button.setToolTip("Rename conversation")
        self._rename_button.setFixedSize(32, 32)
        self._rename_button.setCursor(Qt.CursorShape.PointingHandCursor)
        rename_icon = LineIcon("pencil", size=18, color="#a7b08a")
        rename_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        rename_layout = QHBoxLayout(self._rename_button)
        rename_layout.setContentsMargins(0, 0, 0, 0)
        rename_layout.addWidget(rename_icon, alignment=Qt.AlignmentFlag.AlignCenter)
        self._rename_button.clicked.connect(self._start_rename)
        self._rename_button.hide()
        actions.addWidget(self._rename_button)

        self._delete_button = QToolButton()
        self._delete_button.setObjectName("conversationDeleteButton")
        self._delete_button.setAccessibleName("Delete conversation")
        self._delete_button.setToolTip("Delete")
        self._delete_button.setFixedSize(32, 32)
        self._delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_icon = LineIcon("x", size=16, color="#a7b08a")
        delete_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        delete_layout = QHBoxLayout(self._delete_button)
        delete_layout.setContentsMargins(0, 0, 0, 0)
        delete_layout.addWidget(delete_icon, alignment=Qt.AlignmentFlag.AlignCenter)
        self._delete_button.hide()
        self._delete_button.clicked.connect(self._emit_delete)
        actions.addWidget(self._delete_button)
        actions_host = QWidget()
        actions_host.setObjectName("conversationRowActions")
        actions_host.setLayout(actions)
        layout.addWidget(actions_host, alignment=Qt.AlignmentFlag.AlignTop)

    def set_content(self, *, title: str, message_count: int, updated_at: str) -> None:
        """Populate row labels."""
        self._cancel_rename()
        self._title_label.setText(title)
        self._title_edit.setText(title)
        self._meta_label.setText(_format_conversation_date(updated_at))

    def set_thinking(self, thinking: bool) -> None:
        """Show or hide the in-progress styling indicator."""
        if thinking:
            self._status_label.setText("Thinking…")
            self._status_label.show()
            self._meta_label.hide()
            self.setProperty("thinking", True)
        else:
            self._status_label.hide()
            self._meta_label.show()
            self.setProperty("thinking", False)
        self.style().unpolish(self)
        self.style().polish(self)

    def set_active(self, active: bool) -> None:
        """Toggle the selected conversation highlight."""
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def enterEvent(self, event) -> None:  # type: ignore[override]
        if not self._title_edit.isVisible():
            self._rename_button.show()
            self._delete_button.show()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # type: ignore[override]
        if not self._title_edit.isVisible():
            self._rename_button.hide()
            self._delete_button.hide()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if self._title_edit.isVisible():
            super().mouseReleaseEvent(event)
            return
        if event.button() == Qt.MouseButton.LeftButton:
            if self._rename_button.isVisible() and self._rename_button.underMouse():
                super().mouseReleaseEvent(event)
                return
            if self._delete_button.isVisible() and self._delete_button.underMouse():
                super().mouseReleaseEvent(event)
                return
            self.selected.emit(self._conversation_id)
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        if self._title_edit.isVisible() and event.key() == Qt.Key.Key_Escape:
            self._cancel_rename()
            event.accept()
            return
        super().keyPressEvent(event)

    def _start_rename(self) -> None:
        self._title_label.hide()
        self._title_edit.setText(self._title_label.text())
        self._title_edit.show()
        self._title_edit.setFocus(Qt.FocusReason.OtherFocusReason)
        self._title_edit.selectAll()
        self._rename_button.hide()
        self._delete_button.hide()

    def _commit_rename(self) -> None:
        new_title = self._title_edit.text().strip()
        if not new_title:
            self._cancel_rename()
            return
        if new_title != self._title_label.text():
            self._title_label.setText(new_title)
            self.rename_requested.emit(self._conversation_id, new_title)
        self._cancel_rename()

    def _cancel_rename(self) -> None:
        self._title_edit.hide()
        self._title_label.show()

    def _emit_delete(self) -> None:
        self.delete_requested.emit(self._conversation_id)


class _ConversationTitleBar(QFrame):
    """Inline conversation title with rename affordance."""

    rename_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("conversationTitleBar")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._title_row = QHBoxLayout()
        self._title_row.setContentsMargins(0, 0, 0, 0)
        self._title_row.setSpacing(10)

        self._title_label = QLabel()
        self._title_label.setObjectName("conversationTitle")
        self._title_row.addWidget(self._title_label)

        self._edit_button = QToolButton()
        self._edit_button.setObjectName("conversationRenameButton")
        self._edit_button.setAccessibleName("Rename conversation")
        self._edit_button.setToolTip("Rename conversation")
        self._edit_button.setFixedSize(32, 32)
        self._edit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_icon = LineIcon("pencil", size=20, color="#c9d4a7")
        edit_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        edit_layout = QHBoxLayout(self._edit_button)
        edit_layout.setContentsMargins(0, 0, 0, 0)
        edit_layout.addWidget(edit_icon, alignment=Qt.AlignmentFlag.AlignCenter)
        self._edit_button.clicked.connect(self._start_edit)
        self._title_row.addWidget(self._edit_button)
        self._title_row.addStretch(1)
        root.addLayout(self._title_row)

        self._title_edit = QLineEdit()
        self._title_edit.setObjectName("conversationTitleEdit")
        self._title_edit.hide()
        self._title_edit.returnPressed.connect(self._commit_edit)
        root.addWidget(self._title_edit)

    def set_title(self, title: str, *, editable: bool) -> None:
        """Display the active conversation title."""
        self._cancel_edit()
        self._title_label.setText(title)
        self._title_edit.setText(title)
        self._edit_button.setVisible(editable)
        self.setVisible(bool(title))

    def keyPressEvent(self, event: QKeyEvent) -> None:  # type: ignore[override]
        if self._title_edit.isVisible() and event.key() == Qt.Key.Key_Escape:
            self._cancel_edit()
            event.accept()
            return
        super().keyPressEvent(event)

    def _start_edit(self) -> None:
        self._title_label.hide()
        self._title_edit.setText(self._title_label.text())
        self._title_edit.show()
        self._title_edit.setFocus(Qt.FocusReason.OtherFocusReason)
        self._title_edit.selectAll()
        self._edit_button.hide()

    def _commit_edit(self) -> None:
        new_title = self._title_edit.text().strip()
        if not new_title:
            self._cancel_edit()
            return
        if new_title != self._title_label.text():
            self._title_label.setText(new_title)
            self.rename_requested.emit(new_title)
        self._cancel_edit()

    def _cancel_edit(self) -> None:
        self._title_edit.hide()
        self._title_label.show()
        self._edit_button.show()


class StylistView(BaseView):
    """Premium Adèle stylist experience."""

    route_name = "stylist"
    page_title = "Adèle"

    new_conversation_requested = Signal()
    conversation_selected = Signal(str)
    conversation_deleted = Signal(str)
    conversation_rename_requested = Signal(str, str)
    message_send_requested = Signal(str)
    quick_action_requested = Signal(object)
    retry_message_requested = Signal(str)
    insight_action_requested = Signal(str)
    refresh_requested = Signal()
    clarification_chip_selected = Signal(str, str, object)
    outfit_save_requested = Signal(dict)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("stylistView")
        self.setStyleSheet(STYLIST_QSS_PATH.read_text(encoding="utf-8"))
        self.setAccessibleName("Adèle stylist")
        self._messages: list[dict[str, Any]] = []
        self._items_by_id: dict[str, dict[str, Any]] = {}
        self._outfits_by_id: dict[str, dict[str, Any]] = {}
        self._media_url_resolver = lambda _path: None
        self._media_loader = lambda _url: b""
        self._pending_retry_content: dict[str, str] = {}
        self._user_avatar: QPixmap | None = None
        self._user_initial = "Y"
        self._active_conversation_id: str | None = None
        self._saved_outfit_signatures: set[tuple[str, ...]] = set()
        self._saving_outfit_signature: str | None = None
        self._showing_welcome: bool = True
        self._transition_pending: bool = False
        self._last_rendered_conversation_id: str | None = None
        self._streaming_bubble: MessageBubble | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self._error_banner = ErrorBanner()
        root.addWidget(self._error_banner)
        self._error_banner.hide()

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._build_sidebar())
        body.addWidget(self._build_main_column(), stretch=1)
        root.addLayout(body, stretch=1)

    def _build_sidebar(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("stylistSidebar")
        panel.setFixedWidth(300)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(20, 20, 16, 20)
        layout.setSpacing(16)

        self._new_conversation_button = SecondaryButton("New conversation")
        self._new_conversation_button.setObjectName("newConversationButton")
        self._new_conversation_button.clicked.connect(
            lambda: self.new_conversation_requested.emit()
        )
        layout.addWidget(self._new_conversation_button)

        label = QLabel("History")
        label.setObjectName("sidebarTitle")
        layout.addWidget(label)

        self._conversation_list = QScrollArea()
        self._conversation_list.setObjectName("conversationListScroll")
        self._conversation_list.setWidgetResizable(True)
        self._conversation_list_host = QWidget()
        self._conversation_list_layout = QVBoxLayout(self._conversation_list_host)
        self._conversation_list_layout.setContentsMargins(0, 0, 0, 0)
        self._conversation_list_layout.setSpacing(4)
        self._conversation_list_layout.addStretch(1)
        self._conversation_list.setWidget(self._conversation_list_host)
        layout.addWidget(self._conversation_list, stretch=1)
        return panel

    def _build_main_column(self) -> QWidget:
        column = QFrame()
        column.setObjectName("stylistMain")
        layout = QVBoxLayout(column)
        layout.setContentsMargins(32, 12, 32, 24)
        layout.setSpacing(16)

        self._conversation_title_bar = _ConversationTitleBar()
        self._conversation_title_bar.rename_requested.connect(self._emit_rename)
        self._conversation_title_bar.hide()
        layout.addWidget(self._conversation_title_bar)

        self._welcome_studio = WelcomeStudioWidget()
        self._welcome_studio.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._welcome_studio.quick_action_requested.connect(self._handle_empty_quick_action)

        self._messages_scroll = ChatScrollArea()
        self._messages_scroll.setObjectName("messagesScroll")
        self._messages_host = QWidget()
        self._messages_layout = QVBoxLayout(self._messages_host)
        self._messages_layout.setContentsMargins(0, 2, 10, 2)
        self._messages_layout.setSpacing(6)
        self._messages_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._messages_layout.addStretch(1)
        self._messages_scroll.setWidget(self._messages_host)

        self._center_stack = QStackedWidget()
        self._center_stack.setObjectName("stylistCenterStack")
        self._center_stack.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._center_stack.addWidget(self._welcome_studio)
        self._center_stack.addWidget(self._messages_scroll)
        layout.addWidget(self._center_stack, stretch=1)

        self._toast_label = QLabel()
        self._toast_label.setObjectName("stylistToast")
        self._toast_label.hide()
        layout.addWidget(self._toast_label)

        composer_host = QVBoxLayout()
        composer_host.setSpacing(8)

        composer = QFrame()
        composer.setObjectName("composer")
        composer.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        composer_layout = QHBoxLayout(composer)
        composer_layout.setContentsMargins(18, 12, 12, 12)
        composer_layout.setSpacing(12)

        self._message_input = QLineEdit()
        self._message_input.setObjectName("messageInput")
        self._message_input.setPlaceholderText("Describe what you'd like to wear today…")
        self._message_input.setAccessibleName("Message input")
        self._message_input.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._message_input.returnPressed.connect(lambda: self._emit_send())
        composer_layout.addWidget(self._message_input, stretch=1)

        self._send_button = QPushButton()
        self._send_button.setObjectName("composerSendButton")
        self._send_button.setAccessibleName("Send message")
        self._send_button.setFixedSize(52, 52)
        self._send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        send_icon = LineIcon("send", size=18, color="#0f0f10")
        send_icon.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        send_layout = QHBoxLayout(self._send_button)
        send_layout.setContentsMargins(0, 0, 0, 0)
        send_layout.addWidget(send_icon, alignment=Qt.AlignmentFlag.AlignCenter)
        self._send_button.clicked.connect(lambda: self._emit_send())
        composer_layout.addWidget(self._send_button)
        composer_host.addWidget(composer)
        layout.addLayout(composer_host)
        self._composer = composer
        return column

    def showEvent(self, event) -> None:  # type: ignore[override]
        """Focus the composer when the stylist screen becomes visible."""
        super().showEvent(event)
        if self._message_input.isEnabled():
            self._message_input.setFocus(Qt.FocusReason.OtherFocusReason)

    def update_streaming_assistant_message(self, content: str) -> None:
        """Main-thread incremental update for the in-flight assistant caption."""
        if not content:
            return
        for message in reversed(self._messages):
            if message.get("role") == "assistant" and message.get("id") in {
                "thinking",
                "streaming",
            }:
                message["id"] = "streaming"
                message["status"] = "streaming"
                message["content"] = content
                break

        bubble = self._streaming_bubble
        if bubble is None or not bubble.isVisible():
            self._refresh_streaming_bubble_reference()
            bubble = self._streaming_bubble
        if bubble is None:
            return

        was_at_bottom, distance_from_bottom = self._messages_scroll.capture_scroll_anchor()
        bubble.show_streaming_content(content)
        self._messages_scroll.restore_after_content_change(
            was_at_bottom=was_at_bottom,
            distance_from_bottom=distance_from_bottom,
            animated=False,
        )

    def _refresh_streaming_bubble_reference(self) -> None:
        """Locate the active assistant bubble used for streaming updates."""
        self._streaming_bubble = None
        for message in reversed(self._messages):
            if message.get("role") != "assistant":
                continue
            if message.get("id") not in {"thinking", "streaming"}:
                continue
            for index in range(self._messages_layout.count() - 1):
                item = self._messages_layout.itemAt(index)
                row_host = item.widget() if item is not None else None
                if row_host is None:
                    continue
                bubble = row_host.findChild(MessageBubble)
                if bubble is not None:
                    self._streaming_bubble = bubble
                    return
            return

    def render_state(self, state: StylistViewState) -> None:
        """Render the full stylist view state."""
        self._items_by_id = dict(state.clothing_items_by_id)
        self._outfits_by_id = dict(state.outfits_by_id)
        self._active_conversation_id = state.active_conversation_id
        self._saved_outfit_signatures = set(state.saved_outfit_signatures)
        self._saving_outfit_signature = state.saving_outfit_signature
        self._messages = [
            {
                "id": message.id,
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at,
                "structured_payload": message.structured_payload,
                "status": message.status,
                "error_message": message.error_message,
            }
            for message in state.messages
        ]

        if state.error_message:
            self.show_error(state.error_message)
        else:
            self.clear_error()

        show_welcome = not self._messages and not state.is_loading_messages
        should_animate = self._showing_welcome and not show_welcome and not self._transition_pending
        self._apply_screen_state(show_welcome, animate=should_animate)

        active_conversation = next(
            (entry for entry in state.conversations if entry.id == state.active_conversation_id),
            None,
        )
        active_title = (
            display_conversation_title(active_conversation.title)
            if active_conversation is not None
            else ""
        )
        if show_welcome:
            self._conversation_title_bar.set_title("", editable=False)
        else:
            self._conversation_title_bar.set_title(
                active_title,
                editable=active_conversation is not None,
            )
            if not should_animate:
                self._conversation_title_bar.show()

        self._showing_welcome = show_welcome

        if state.active_conversation_id != self._last_rendered_conversation_id:
            self._messages_scroll.enable_stick_to_bottom()
            self._last_rendered_conversation_id = state.active_conversation_id

        self._render_conversation_list(state)
        self._render_messages()

        sending = state.is_sending
        self._send_button.setEnabled(not sending)
        self._message_input.setEnabled(True)
        self._message_input.setReadOnly(False)
        self._new_conversation_button.setEnabled(not sending)

        if state.toast_message:
            self._toast_label.setText(state.toast_message)
            self._toast_label.show()
        else:
            self._toast_label.hide()

        if state.user_avatar_bytes:
            pixmap = QPixmap()
            if pixmap.loadFromData(state.user_avatar_bytes):
                self._user_avatar = pixmap
        self._user_initial = state.user_initial or "Y"

    def set_media_resolvers(
        self,
        *,
        media_url_resolver,
        media_loader,
    ) -> None:
        """Inject media helpers from the model layer."""
        self._media_url_resolver = media_url_resolver
        self._media_loader = media_loader

    def message_input_text(self) -> str:
        """Return the current composer text."""
        return self._message_input.text().strip()

    def clear_message_input(self) -> None:
        """Clear the composer."""
        self._message_input.clear()

    def show_error(self, message: str) -> None:
        """Display a banner error."""
        self._error_banner.show_message(message)

    def clear_error(self) -> None:
        """Hide the banner error."""
        self._error_banner.clear_message()

    def remember_retry_content(self, message_id: str, content: str) -> None:
        """Store content for a failed message retry."""
        self._pending_retry_content[message_id] = content

    def pop_retry_content(self, message_id: str) -> str | None:
        """Return stored retry content."""
        return self._pending_retry_content.pop(message_id, None)

    def confirm_delete_conversation(self, title: str) -> bool:
        """Ask the user to confirm conversation deletion."""
        _ = title
        dialog = QMessageBox(self)
        dialog.setIcon(QMessageBox.Icon.Warning)
        dialog.setWindowTitle("Delete Conversation")
        dialog.setText("Are you sure you want to permanently delete this conversation?")
        cancel_button = dialog.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        delete_button = dialog.addButton("Delete", QMessageBox.ButtonRole.DestructiveRole)
        dialog.setDefaultButton(cancel_button)
        dialog.exec()
        return dialog.clickedButton() is delete_button

    def _render_conversation_list(self, state: StylistViewState) -> None:
        while self._conversation_list_layout.count() > 1:
            item = self._conversation_list_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        for conversation in state.conversations:
            row = _ConversationRow(conversation.id)
            row.set_content(
                title=display_conversation_title(conversation.title),
                message_count=conversation.message_count,
                updated_at=conversation.updated_at,
            )
            row.set_active(conversation.id == state.active_conversation_id)
            row.set_thinking(
                state.is_sending and conversation.id == state.active_conversation_id
            )
            row.selected.connect(self.conversation_selected)
            row.delete_requested.connect(self.conversation_deleted)
            row.rename_requested.connect(self._emit_row_rename)
            self._conversation_list_layout.insertWidget(
                self._conversation_list_layout.count() - 1,
                row,
            )

    def _destroy_message_widget(self, widget: QWidget | None) -> None:
        """Safely tear down a message row before deferred deletion."""
        if widget is None:
            return
        from modules.stylist.widgets import ChatMessageRow, ThinkingIndicator

        for indicator in widget.findChildren(ThinkingIndicator):
            indicator.stop_animation()
        for row in widget.findChildren(ChatMessageRow):
            row.deleteLater()
        widget.deleteLater()

    def _message_detail_mode(self, index: int) -> bool:
        """Return True when the user explicitly asked for deeper outfit reasoning."""
        for prior_index in range(index - 1, -1, -1):
            prior = self._messages[prior_index]
            role = str(prior.get("role") or "")
            if role == "user":
                return wants_detailed_explanation(str(prior.get("content") or ""))
            if role == "assistant":
                break
        return False

    def _render_messages(self) -> None:
        was_at_bottom, distance_from_bottom = self._messages_scroll.capture_scroll_anchor()
        self._streaming_bubble = None

        while self._messages_layout.count() > 1:
            item = self._messages_layout.takeAt(0)
            self._destroy_message_widget(item.widget())

        for index, message in enumerate(self._messages):
            is_user = str(message.get("role") or "") == "user"
            row_host = QWidget()
            row_host.setObjectName("chatMessageHost")
            host_layout = QHBoxLayout(row_host)
            host_layout.setContentsMargins(0, 2, 0, 2)
            host_layout.setSpacing(0)
            row = ChatMessageRow(
                {
                    **message,
                    "detail_mode": self._message_detail_mode(index),
                },
                items_by_id=self._items_by_id,
                outfits_by_id=self._outfits_by_id,
                media_url_resolver=self._media_url_resolver,
                media_loader=self._media_loader,
                user_avatar=self._user_avatar,
                user_initial=self._user_initial,
                animate=index == len(self._messages) - 1
                and not is_user
                and str(message.get("status") or "") not in {"thinking", "streaming"},
                saved_outfit_signatures=self._saved_outfit_signatures,
                saving_outfit_signature=self._saving_outfit_signature,
            )
            row.setMaximumWidth(780)
            row.retry_requested.connect(self.retry_message_requested)
            row.insight_action_requested.connect(self.insight_action_requested)
            row.outfit_save_requested.connect(self.outfit_save_requested)
            if is_user:
                host_layout.addStretch(1)
                host_layout.addWidget(row)
            else:
                host_layout.addWidget(row)
                host_layout.addStretch(1)
            self._messages_layout.insertWidget(self._messages_layout.count() - 1, row_host)
            if (
                not is_user
                and str(message.get("id") or "") in {"thinking", "streaming"}
            ):
                self._streaming_bubble = row.findChild(MessageBubble)

        self._messages_scroll.restore_after_content_change(
            was_at_bottom=was_at_bottom,
            distance_from_bottom=distance_from_bottom,
            animated=True,
        )

    def _emit_rename(self, title: str) -> None:
        if self._active_conversation_id:
            self.conversation_rename_requested.emit(self._active_conversation_id, title)

    def _emit_row_rename(self, conversation_id: str, title: str) -> None:
        self.conversation_rename_requested.emit(conversation_id, title)

    def _emit_send(self) -> None:
        text = self.message_input_text()
        logger.info("View._emit_send text=%r enabled=%s", text, self._send_button.isEnabled())
        if text:
            self._messages_scroll.enable_stick_to_bottom()
            self.message_send_requested.emit(text)

    def _apply_screen_state(self, welcome: bool, *, animate: bool = False) -> None:
        """Switch between welcome studio and conversation modes."""
        if welcome:
            self._transition_pending = False
            self._welcome_studio.set_opacity(1.0)
            self._center_stack.setCurrentWidget(self._welcome_studio)
            self._conversation_title_bar.hide()
            return

        if animate:
            self._transition_pending = True
            self._center_stack.setCurrentWidget(self._welcome_studio)
            self._welcome_studio.fade_out(on_finished=self._finish_welcome_transition)
            return

        self._center_stack.setCurrentWidget(self._messages_scroll)
        self._conversation_title_bar.show()

    def _finish_welcome_transition(self) -> None:
        """Complete the welcome-to-conversation fade."""
        self._transition_pending = False
        self._center_stack.setCurrentWidget(self._messages_scroll)
        self._conversation_title_bar.show()

    def _handle_quick_action(self, action_id: str) -> None:
        logger.info("View._handle_quick_action action_id=%r", action_id)
        action = QUICK_ACTIONS_BY_ID.get(action_id)
        if action is not None:
            logger.info("View emitting quick_action_requested for %r", action.action_id)
            self.quick_action_requested.emit(action)
        else:
            logger.warning("View quick action not found: %r", action_id)

    def _handle_empty_quick_action(self, action_id: str) -> None:
        self._handle_quick_action(action_id)
