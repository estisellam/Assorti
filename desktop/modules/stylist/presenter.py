"""Adèle stylist desktop presenter."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from core.api_client import ApiClientError
from core.api_errors import should_surface_api_error, should_surface_error_message
from modules.stylist.conversation_profile import (
    CLARIFICATION_FOLLOW_UP,
    ConversationProfile,
    choices_for_field,
    follow_up_choices_from_payload,
    infer_pending_clarification_field,
    suggestions_for_intent,
)
from modules.stylist.conversation_titles import (
    display_conversation_title,
    infer_conversation_title,
    is_default_conversation_title,
)
from modules.stylist.dto import (
    ConversationSummaryState,
    MESSAGE_STATUS_COMPLETE,
    MESSAGE_STATUS_ERROR,
    MESSAGE_STATUS_SENT,
    MESSAGE_STATUS_STREAMING,
    MESSAGE_STATUS_THINKING,
    MessageState,
    StylistViewState,
)
from modules.stylist.graceful_errors import (
    is_timeout_error_message,
    recovery_exhausted_message,
    recovery_waiting_message,
    to_friendly_stylist_error,
)
from modules.stylist.model import StylistModel
from modules.stylist.response_recovery import (
    RECOVERY_MAX_POLLS,
    RECOVERY_POLL_INTERVAL_MS,
    find_completed_exchange,
)
from modules.stylist.view import StylistView
from modules.stylist.worker import (
    StreamTaskWorker,
    TaskFinisher,
    TaskWorker,
    connect_worker_lifecycle,
)
from PySide6.QtCore import QObject, QThread, QTimer, Qt, Slot
from shiboken6 import isValid
from shared.base import BasePresenter

logger = logging.getLogger(__name__)

_TRANSIENT_MESSAGE_IDS = frozenset(
    {"thinking", "streaming", "graceful-error", "recovery-waiting"}
)


class StylistPresenter(BasePresenter[StylistView, StylistModel]):
    """Coordinate Adèle stylist interactions."""

    def __init__(self, view: StylistView, model: StylistModel) -> None:
        super().__init__(view, model)
        self._state = StylistViewState()
        self._profile = ConversationProfile()
        self._threads: list[QThread] = []
        self._workers: list[QObject] = []
        self._task_finishers: list[TaskFinisher] = []
        self._thread_host = QObject(self.view)
        self._pending_send: dict[str, Any] | None = None
        self._creating_conversation = False
        self._last_send_payload: dict[str, Any] | None = None
        self._auto_title_pending = False
        self._active_intent: str | None = None
        self._route_visibility_checker: Callable[[], bool] | None = None
        self._generation_complete_notifier: Callable[[str], None] | None = None
        self._generation_activity_listener: Callable[[bool], None] | None = None
        self._outfit_saved_listener: Callable[[dict[str, Any]], None] | None = None
        self._recovery_context: dict[str, Any] | None = None
        self._recovery_polls = 0
        self._recovery_poll_in_flight = False
        self._recovery_timer = QTimer()
        self._recovery_timer.setInterval(RECOVERY_POLL_INTERVAL_MS)
        self._recovery_timer.timeout.connect(self._poll_for_recovery)

        self.view.set_media_resolvers(
            media_url_resolver=self.model.resolve_media_url,
            media_loader=self.model.load_media,
        )
        self.view.destroyed.connect(lambda *_args: self._on_view_destroyed())
        self.view.refresh_requested.connect(lambda: self.bootstrap())
        self.view.new_conversation_requested.connect(lambda: self.create_conversation())
        self.view.conversation_selected.connect(
            lambda conversation_id: self.select_conversation(conversation_id)
        )
        self.view.conversation_deleted.connect(
            lambda conversation_id: self.delete_conversation(conversation_id)
        )
        self.view.conversation_rename_requested.connect(
            lambda conversation_id, title: self.rename_conversation(conversation_id, title)
        )
        self.view.message_send_requested.connect(
            lambda content: self.send_message(content)
        )
        self.view.quick_action_requested.connect(
            lambda action: self.send_quick_action(action)
        )
        self.view.retry_message_requested.connect(
            lambda message_id: self.retry_message(message_id)
        )
        self.view.clarification_chip_selected.connect(
            lambda field, label, value: self.send_clarification_chip(field, label, value)
        )
        self.view.insight_action_requested.connect(
            lambda prompt: self.send_message(prompt)
        )
        self.view.outfit_save_requested.connect(self.save_generated_outfit)
        logger.info("StylistPresenter initialized and view signals connected")
        self.bootstrap()

    def set_route_visibility_checker(self, checker: Callable[[], bool]) -> None:
        """Register a callback that returns True while the stylist screen is visible."""
        self._route_visibility_checker = checker

    def set_generation_complete_notifier(self, notifier: Callable[[str], None]) -> None:
        """Register a callback for off-page generation completion notifications."""
        self._generation_complete_notifier = notifier

    def set_generation_activity_listener(self, listener: Callable[[bool], None]) -> None:
        """Register a callback when background generation starts or finishes."""
        self._generation_activity_listener = listener

    def set_outfit_saved_listener(
        self,
        listener: Callable[[dict[str, Any]], None] | None,
    ) -> None:
        """Register a callback when an Adèle-generated outfit is saved."""
        self._outfit_saved_listener = listener

    @property
    def is_generating(self) -> bool:
        """Return True while Adèle is processing an active conversation request."""
        return self._state.is_sending

    def _server_message_count(self) -> int:
        """Count persisted messages currently shown in the active conversation."""
        return sum(
            1
            for message in self._state.messages
            if not message.id.startswith("local-user-")
            and message.id not in _TRANSIENT_MESSAGE_IDS
        )

    def _stop_response_recovery(self) -> None:
        """Cancel automatic recovery polling."""
        self._recovery_timer.stop()
        self._recovery_context = None
        self._recovery_polls = 0
        self._recovery_poll_in_flight = False

    def _start_response_recovery(
        self,
        *,
        sent_content: str,
        baseline_message_count: int,
    ) -> None:
        """Poll the backend after a timeout in case Adèle still completes the look."""
        conversation_id = self._state.active_conversation_id
        if not conversation_id:
            return
        self._recovery_context = {
            "conversation_id": conversation_id,
            "sent_content": sent_content,
            "baseline_message_count": baseline_message_count,
        }
        self._recovery_polls = 0
        self._recovery_poll_in_flight = False
        seed = f"{conversation_id}:{sent_content}"
        self._state.toast_message = recovery_waiting_message(seed=seed)
        self._state.is_sending = True
        self._set_generation_active(True)
        self._state.messages = [
            message for message in self._state.messages if message.id != "graceful-error"
        ]
        if not any(message.id in {"thinking", "streaming"} for message in self._state.messages):
            self._state.messages.append(
                MessageState(
                    id="thinking",
                    role="assistant",
                    content="",
                    created_at="",
                    status=MESSAGE_STATUS_THINKING,
                )
            )
        self._render()
        self._poll_for_recovery()
        self._recovery_timer.start()

    def _poll_for_recovery(self) -> None:
        """Fetch the active conversation and recover a late assistant response if present."""
        if not self._view_is_alive() or self._recovery_context is None:
            return
        if self._recovery_poll_in_flight:
            return
        if self._recovery_polls >= RECOVERY_MAX_POLLS:
            self._handle_recovery_exhausted()
            return

        self._recovery_polls += 1
        self._recovery_poll_in_flight = True
        conversation_id = str(self._recovery_context["conversation_id"])

        def operation() -> dict[str, Any]:
            return self.model.get_conversation(conversation_id)

        self._run_task(
            operation=operation,
            on_success=self._handle_recovery_poll_result,
            on_failure=self._handle_recovery_poll_failed,
            preserve_sending=True,
            task_name="recovery_poll",
        )

    def _handle_recovery_poll_result(self, conversation: dict[str, Any]) -> None:
        self._recovery_poll_in_flight = False
        if not self._view_is_alive() or self._recovery_context is None:
            return

        exchange = find_completed_exchange(
            list(conversation.get("messages", [])),
            sent_content=str(self._recovery_context["sent_content"]),
            baseline_message_count=int(self._recovery_context["baseline_message_count"]),
        )
        if exchange is None:
            if self._recovery_polls >= RECOVERY_MAX_POLLS:
                self._handle_recovery_exhausted()
            return

        user_message, assistant_message = exchange
        self._stop_response_recovery()
        self._state.toast_message = None
        self._state.messages = [
            message
            for message in self._state.messages
            if message.id not in {"thinking", "streaming"} and not message.id.startswith("local-user-")
        ]
        self._state.messages.append(
            MessageState(
                id=str(user_message["id"]),
                role="user",
                content=str(user_message["content"]),
                created_at=str(user_message.get("created_at") or ""),
                status=MESSAGE_STATUS_COMPLETE,
            )
        )
        self._state.messages.append(
            MessageState(
                id=str(assistant_message["id"]),
                role="assistant",
                content=str(assistant_message["content"]),
                created_at=str(assistant_message.get("created_at") or ""),
                structured_payload=assistant_message.get("structured_payload"),
                status=MESSAGE_STATUS_COMPLETE,
            )
        )
        self._state.is_sending = False
        self._set_generation_active(False)
        structured = assistant_message.get("structured_payload") or {}
        response_intent = str(structured.get("active_intent") or "")
        if response_intent:
            self._active_intent = response_intent
            self._state.active_intent = response_intent
        self._render()
        self.bootstrap()
        self._maybe_notify_generation_complete(success=True)

    def _handle_recovery_poll_failed(self, message: str) -> None:
        self._recovery_poll_in_flight = False
        if not self._view_is_alive():
            return
        if self._recovery_polls >= RECOVERY_MAX_POLLS:
            self._handle_recovery_exhausted()

    def _handle_recovery_exhausted(self) -> None:
        """Stop polling and explain that the look may still arrive in this thread."""
        if not self._view_is_alive():
            return
        seed = str(self._recovery_context.get("conversation_id") if self._recovery_context else "stylist")
        self._stop_response_recovery()
        self._state.toast_message = None
        self._state.messages = [
            message for message in self._state.messages if message.id not in {"thinking", "streaming"}
        ]
        self._state.messages.append(
            MessageState(
                id="graceful-error",
                role="assistant",
                content=recovery_exhausted_message(seed=seed),
                created_at="",
                status=MESSAGE_STATUS_COMPLETE,
            )
        )
        self._state.is_sending = False
        self._set_generation_active(False)
        self._render()
        self._maybe_notify_generation_complete(success=False)

    def _view_is_alive(self) -> bool:
        """Return True while the bound view has not been destroyed."""
        return isValid(self.view)

    def _on_view_destroyed(self) -> None:
        """Views are cached across navigation; do not cancel in-flight generation."""
        logger.info("Stylist view destroyed")

    def _is_stylist_visible(self) -> bool:
        checker = getattr(self, "_route_visibility_checker", None)
        if checker is None:
            return True
        return checker()

    def _set_generation_active(self, active: bool) -> None:
        listener = getattr(self, "_generation_activity_listener", None)
        if listener is not None:
            listener(active)

    def _maybe_notify_generation_complete(self, *, success: bool) -> None:
        if self._is_stylist_visible():
            return
        notifier = getattr(self, "_generation_complete_notifier", None)
        if notifier is None:
            return
        message = (
            "Adèle has finished styling your outfit."
            if success
            else "Your styling recommendation is ready."
        )
        notifier(message)

    def bootstrap(self) -> None:
        """Load conversations and reference wardrobe data."""
        self._run_task(
            operation=self._load_bootstrap_data,
            on_success=self._handle_bootstrap_loaded,
            loading_conversations=True,
            task_name="bootstrap",
        )

    def create_conversation(self) -> None:
        """Create and activate a new conversation."""
        if self._creating_conversation:
            logger.info(
                "Presenter.create_conversation skipped: creation already in progress"
            )
            return
        self._creating_conversation = True
        self._profile = ConversationProfile()
        logger.info("Presenter.create_conversation()")
        self._run_task(
            operation=self.model.create_conversation,
            on_success=self._handle_conversation_created,
            on_failure=self._handle_conversation_create_failed,
            loading_conversations=True,
            task_name="create_conversation",
        )

    def _handle_conversation_create_failed(self, message: str) -> None:
        self._creating_conversation = False
        self._handle_task_failed(message)

    def select_conversation(self, conversation_id: str) -> None:
        """Load messages for a conversation."""
        self._stop_response_recovery()
        self._state.active_conversation_id = conversation_id
        self._render()
        self._run_task(
            operation=lambda: self.model.get_conversation(conversation_id),
            on_success=self._handle_conversation_loaded,
            loading_messages=True,
            task_name="load_conversation",
        )

    def delete_conversation(self, conversation_id: str) -> None:
        """Delete a conversation after confirmation."""
        title = "this conversation"
        for conversation in self._state.conversations:
            if conversation.id == conversation_id:
                title = display_conversation_title(conversation.title)
                break
        if not self.view.confirm_delete_conversation(title):
            return

        deleted_was_active = self._state.active_conversation_id == conversation_id
        if deleted_was_active:
            self._stop_response_recovery()

        def operation() -> None:
            self.model.delete_conversation(conversation_id)

        def on_success(_: object) -> None:
            if not self._view_is_alive():
                return
            self._state.conversations = [
                entry for entry in self._state.conversations if entry.id != conversation_id
            ]
            if deleted_was_active:
                self._state.active_conversation_id = None
                self._state.messages = []
                self._state.is_sending = False
                self._set_generation_active(False)
                self._profile = ConversationProfile()
            self._render()
            self.bootstrap()

        self._run_task(
            operation=operation,
            on_success=on_success,
            loading_conversations=True,
            task_name="delete_conversation",
        )

    def rename_conversation(self, conversation_id: str, title: str) -> None:
        """Rename a conversation and refresh sidebar state."""
        normalized = title.strip()
        if not normalized:
            return
        for conversation in self._state.conversations:
            if conversation.id == conversation_id:
                conversation.title = normalized
                break
        self._render()
        self._run_task(
            operation=lambda: self.model.update_conversation_title(
                conversation_id,
                normalized,
            ),
            on_success=self._handle_conversation_renamed,
            task_name="rename_conversation",
        )

    def send_clarification_chip(self, field_name: str, label: str, value: str | int) -> None:
        """Send a structured clarification answer from a chip selection."""
        logger.info(
            "Presenter.send_clarification_chip field=%r label=%r value=%r",
            field_name,
            label,
            value,
        )
        if field_name == CLARIFICATION_FOLLOW_UP:
            self.send_message(str(value))
            return
        self._profile.apply_chip(field_name, value=value)
        if not self._state.active_conversation_id:
            self._pending_send = {"content": label, "profile_payload": self._profile.to_message_payload()}
            self.create_conversation()
            return
        self._send_payload({"content": label, **self._profile.to_message_payload()})

    def send_message(self, content: str) -> None:
        """Send a free-form user message."""
        logger.info("Presenter.send_message(%r)", content)
        trimmed = content.strip()
        if not trimmed:
            logger.info("Presenter.send_message skipped: empty content")
            return
        if not self._state.active_conversation_id:
            self._pending_send = {"content": trimmed}
            self.view.clear_message_input()
            self.create_conversation()
            return
        self._send_payload(
            {
                "content": trimmed,
                **self._profile.to_message_payload(),
            }
        )

    def send_quick_action(self, action: object) -> None:
        """Send a quick action as an explicit-intent message."""
        logger.info("Presenter.send_quick_action(%r)", action)
        if not self._state.active_conversation_id:
            self._pending_send = {"quick_action": action}
            self.create_conversation()
            return
        self._dispatch_quick_action(action)

    def launch_for_calendar_event(self, event: dict[str, Any]) -> None:
        """Open Adèle with an event-aware outfit request."""
        title = str(event.get("title") or "my event").strip()
        occasion_label = str(event.get("occasion") or "special occasion").strip()
        requested_occasion = occasion_label.lower().replace(" ", "_")
        date_label = str(event.get("date_label") or event.get("starts_at") or "").strip()
        location = str(event.get("location") or "").strip()
        dress_code = str(event.get("dress_code") or "").strip()

        message_parts = [f"Help me build an outfit for {title}"]
        if date_label:
            message_parts.append(f"on {date_label}")
        if location:
            message_parts.append(f"at {location}")
        if dress_code:
            message_parts.append(f"dress code: {dress_code}")
        message = ". ".join(message_parts) + "."

        self._profile.apply_chip("occasion", value=requested_occasion)
        self._active_intent = "outfit_recommendation"
        payload = {
            "content": message,
            "explicit_intent": "outfit_recommendation",
            "requested_occasion": requested_occasion,
            **self._profile.to_message_payload(),
        }
        if not self._state.active_conversation_id:
            self._pending_send = payload
            self.create_conversation()
            return
        self._send_payload(payload)

    def retry_message(self, message_id: str) -> None:
        """Retry a failed message using stored content."""
        payload = getattr(self, "_last_send_payload", None)
        if payload and payload.get("content"):
            self._send_payload(dict(payload))
            return
        content = self.view.pop_retry_content(message_id)
        if content:
            self.send_message(content)

    def _dispatch_quick_action(self, action: object) -> None:
        from modules.stylist.dto import QuickActionSpec

        if not isinstance(action, QuickActionSpec):
            return
        if action.requested_occasion:
            self._profile.apply_chip("occasion", value=action.requested_occasion)
        if action.requested_style:
            self._profile.apply_chip("style", value=action.requested_style)
        if action.requested_season:
            self._profile.apply_chip("season", value=action.requested_season)
        self._active_intent = action.explicit_intent
        self._send_payload(
            {
                "content": action.message,
                "explicit_intent": action.explicit_intent,
                "requested_occasion": action.requested_occasion,
                "requested_season": action.requested_season,
                "requested_style": action.requested_style,
                **self._profile.to_message_payload(),
            }
        )

    def _send_payload(self, payload: dict[str, Any]) -> None:
        conversation_id = self._state.active_conversation_id
        if not conversation_id:
            return
        if self._state.is_sending:
            logger.info("Presenter._send_payload skipped: generation already in progress")
            return

        self._last_send_payload = dict(payload)
        self._state.toast_message = None
        self._stop_response_recovery()
        baseline_message_count = self._server_message_count()

        optimistic = MessageState(
            id=f"local-user-{len(self._state.messages)}",
            role="user",
            content=str(payload["content"]),
            created_at="",
            status=MESSAGE_STATUS_SENT,
        )
        thinking = MessageState(
            id="thinking",
            role="assistant",
            content="",
            created_at="",
            status=MESSAGE_STATUS_THINKING,
        )
        self._state.messages.extend([optimistic, thinking])
        self._state.is_sending = True
        self._set_generation_active(True)
        self._render()
        self.view.clear_message_input()

        send_kwargs = {
            "content": str(payload["content"]),
            "explicit_intent": payload.get("explicit_intent"),
            "requested_style": payload.get("requested_style"),
            "requested_occasion": payload.get("requested_occasion"),
            "requested_season": payload.get("requested_season"),
            "creativity_level": payload.get("creativity_level"),
        }

        def stream_operation():
            return self.model.stream_message(conversation_id, **send_kwargs)

        def fallback_operation() -> dict[str, Any]:
            return self.model.send_message(conversation_id, **send_kwargs)

        self._run_stream_task(
            stream_operation=stream_operation,
            fallback_operation=fallback_operation,
            on_success=self._handle_message_sent,
            on_failure=self._handle_message_failed,
            on_token=self._handle_stream_token,
            task_name="stream_message",
        )
        self.view.remember_retry_content(optimistic.id, str(payload["content"]))
        self._recovery_baseline_message_count = baseline_message_count

    def _load_bootstrap_data(self) -> dict[str, Any]:
        conversations = self.model.list_conversations()
        clothing_items = self.model.list_clothing_items()
        outfits = self.model.list_outfits()
        image_paths = [
            str(item["image_path"])
            for item in clothing_items
            if item.get("image_path")
        ]
        for outfit in outfits:
            for item in outfit.get("items", []):
                if item.get("image_path"):
                    image_paths.append(str(item["image_path"]))
        self.model.preload_media(image_paths)
        avatar_bytes, initial = self.model.load_user_avatar()
        return {
            "conversations": conversations,
            "clothing_items": clothing_items,
            "outfits": outfits,
            "user_avatar_bytes": avatar_bytes,
            "user_initial": initial,
        }

    def _handle_bootstrap_loaded(self, payload: dict[str, Any]) -> None:
        if not self._view_is_alive():
            return
        self._state.conversations = self._map_conversations(payload.get("conversations", {}))
        self._state.clothing_items_by_id = {
            str(item["id"]): item for item in payload.get("clothing_items", [])
        }
        self._state.outfits_by_id = {
            str(outfit["id"]): self._normalize_outfit(outfit)
            for outfit in payload.get("outfits", [])
        }
        self._state.saved_outfit_signatures = self._collect_saved_outfit_signatures()
        self._state.user_avatar_bytes = payload.get("user_avatar_bytes")
        self._state.user_initial = str(payload.get("user_initial") or "Y")
        if self._state.conversations and not self._state.active_conversation_id:
            self.select_conversation(self._state.conversations[0].id)
        elif (
            self._state.active_conversation_id
            and not any(
                entry.id == self._state.active_conversation_id
                for entry in self._state.conversations
            )
        ):
            self._state.active_conversation_id = None
            self._state.messages = []
            self._render()
        else:
            self._render()

    def _normalize_outfit(self, outfit: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(outfit)
        if "items" not in normalized and normalized.get("clothing_items"):
            normalized["items"] = normalized["clothing_items"]
        return normalized

    def _handle_conversation_created(self, conversation: dict[str, Any]) -> None:
        if not self._view_is_alive():
            return
        self._creating_conversation = False
        logger.info("Presenter conversation created: %s", conversation.get("id"))
        conversation_id = str(conversation["id"])
        self._state.active_conversation_id = conversation_id
        self._state.messages = []
        self._render()
        pending = self._pending_send
        self._pending_send = None
        self.bootstrap()
        if pending is not None:
            if "quick_action" in pending:
                self._dispatch_quick_action(pending["quick_action"])
            elif "content" in pending:
                profile_payload = pending.get("profile_payload") or {}
                self._send_payload({"content": str(pending["content"]), **profile_payload})

    def _handle_conversation_loaded(self, conversation: dict[str, Any]) -> None:
        if not self._view_is_alive():
            return
        self._state.active_conversation_id = str(conversation["id"])
        self._profile = ConversationProfile()
        self._state.messages = [
            MessageState(
                id=str(message["id"]),
                role=str(message["role"]),
                content=str(message["content"]),
                created_at=str(message.get("created_at") or ""),
                structured_payload=message.get("structured_payload"),
            )
            for message in conversation.get("messages", [])
        ]
        self._render()

    def _handle_message_sent(self, response: dict[str, Any]) -> None:
        if not self._view_is_alive():
            return
        self._stop_response_recovery()
        self._state.messages = [
            message
            for message in self._state.messages
            if message.id not in {"thinking", "streaming"} and not message.id.startswith("local-user-")
        ]
        self._state.messages.append(
            MessageState(
                id=str(response["user_message"]["id"]),
                role="user",
                content=str(response["user_message"]["content"]),
                created_at=str(response["user_message"].get("created_at") or ""),
                status=MESSAGE_STATUS_COMPLETE,
            )
        )
        assistant = response["assistant_message"]
        self._state.messages.append(
            MessageState(
                id=str(assistant["id"]),
                role="assistant",
                content=str(assistant["content"]),
                created_at=str(assistant.get("created_at") or ""),
                structured_payload=assistant.get("structured_payload")
                or response.get("structured_response"),
                status=MESSAGE_STATUS_COMPLETE,
            )
        )
        self._state.is_sending = False
        self._set_generation_active(False)
        structured = assistant.get("structured_payload") or response.get("structured_response") or {}
        response_intent = str(response.get("intent") or structured.get("active_intent") or "")
        intent_source = str(response.get("intent_source") or "")
        if intent_source == "graceful_outfit_failure_recovery":
            response_intent = "outfit_recommendation"
        if response_intent:
            self._active_intent = response_intent
            self._state.active_intent = response_intent
        self._maybe_auto_title_conversation()
        if not getattr(self, "_auto_title_pending", False):
            self.bootstrap()
        self._maybe_notify_generation_complete(success=True)

    @Slot(str)
    def _handle_stream_token(self, text: str) -> None:
        """Append streamed caption text on the main thread without rebuilding widgets."""
        if not self._view_is_alive() or not text:
            return
        updated = False
        for message in reversed(self._state.messages):
            if message.id in {"thinking", "streaming"}:
                message.id = "streaming"
                message.status = MESSAGE_STATUS_STREAMING
                message.content = f"{message.content or ''}{text}"
                updated = True
                break
        if updated:
            self.view.update_streaming_assistant_message(
                next(
                    message.content
                    for message in reversed(self._state.messages)
                    if message.id == "streaming"
                )
            )

    def _handle_conversation_renamed(self, summary: dict[str, Any]) -> None:
        if not self._view_is_alive():
            return
        conversation_id = str(summary["id"])
        for conversation in self._state.conversations:
            if conversation.id == conversation_id:
                conversation.title = str(summary.get("title") or conversation.title)
                conversation.message_count = int(
                    summary.get("message_count") or conversation.message_count
                )
                conversation.updated_at = str(summary.get("updated_at") or conversation.updated_at)
                break
        self._render()

    def _maybe_auto_title_conversation(self) -> None:
        """Persist an inferred title when the conversation still uses the default label."""
        conversation_id = self._state.active_conversation_id
        payload = getattr(self, "_last_send_payload", None)
        if not conversation_id or not payload:
            return
        current = next(
            (entry for entry in self._state.conversations if entry.id == conversation_id),
            None,
        )
        if current is None or not is_default_conversation_title(current.title):
            return
        title = infer_conversation_title(
            content=str(payload.get("content", "")),
            explicit_intent=payload.get("explicit_intent"),
            requested_occasion=payload.get("requested_occasion"),
            requested_style=payload.get("requested_style"),
            requested_season=payload.get("requested_season"),
        )
        for conversation in self._state.conversations:
            if conversation.id == conversation_id:
                conversation.title = title
                break
        self._auto_title_pending = True
        self._run_task(
            operation=lambda: self.model.update_conversation_title(conversation_id, title),
            on_success=lambda _: self._finish_auto_title(),
            on_failure=lambda _: self._finish_auto_title(),
            task_name="auto_title_conversation",
        )

    def _finish_auto_title(self) -> None:
        self._auto_title_pending = False
        self.bootstrap()

    def _handle_message_failed(self, message: str) -> None:
        if not self._view_is_alive():
            return
        if not message or not should_surface_error_message(message):
            self._stop_response_recovery()
            self._state.messages = [
                entry
                for entry in self._state.messages
                if entry.id not in {"thinking", "streaming"} and not entry.id.startswith("local-user-")
            ]
            self._state.is_sending = False
            self._set_generation_active(False)
            self._render()
            return
        seed = self._state.active_conversation_id or "stylist"
        if "conversation was not found" in message.lower():
            self._stop_response_recovery()
            self._state.active_conversation_id = None
            self._state.messages = [
                entry
                for entry in self._state.messages
                if entry.id not in {"thinking", "streaming"} and not entry.id.startswith("local-user-")
            ]
            self._state.is_sending = False
            self._set_generation_active(False)
            self._state.error_message = message
            self.bootstrap()
            return

        if is_timeout_error_message(message):
            sent_content = str(getattr(self, "_last_send_payload", {}).get("content", "")).strip()
            if sent_content and self._state.active_conversation_id:
                logger.info(
                    "Presenter starting response recovery conversation_id=%s",
                    self._state.active_conversation_id,
                )
                baseline = getattr(
                    self,
                    "_recovery_baseline_message_count",
                    self._server_message_count(),
                )
                self._start_response_recovery(
                    sent_content=sent_content,
                    baseline_message_count=baseline,
                )
                return

        self._stop_response_recovery()
        friendly = to_friendly_stylist_error(message, seed=f"{seed}:{len(self._state.messages)}")
        self._state.messages = [
            entry for entry in self._state.messages if entry.id not in {"thinking", "streaming"}
        ]
        self._state.messages.append(
            MessageState(
                id="graceful-error",
                role="assistant",
                content=friendly,
                created_at="",
                status=MESSAGE_STATUS_COMPLETE,
            )
        )
        self._state.is_sending = False
        self._set_generation_active(False)
        self._state.error_message = None
        self._render()
        self._maybe_notify_generation_complete(success=False)

    def _map_conversations(self, payload: dict[str, Any]) -> list[ConversationSummaryState]:
        items = payload.get("items", [])
        mapped: list[ConversationSummaryState] = []
        for entry in items:
            mapped.append(
                ConversationSummaryState(
                    id=str(entry["id"]),
                    title=str(entry.get("title") or "New conversation"),
                    message_count=int(entry.get("message_count") or 0),
                    updated_at=str(entry.get("updated_at") or ""),
                )
            )
        mapped.sort(key=lambda item: item.updated_at, reverse=True)
        return mapped

    def _run_task(
        self,
        *,
        operation,
        on_success,
        on_failure=None,
        loading_conversations: bool = False,
        loading_messages: bool = False,
        sending: bool = False,
        preserve_messages: bool = False,
        preserve_sending: bool = False,
        task_name: str = "task",
    ) -> None:
        if not self._view_is_alive():
            logger.warning("Presenter._run_task skipped: view is no longer alive")
            return

        if loading_conversations:
            self._state.is_loading_conversations = True
        if loading_messages:
            self._state.is_loading_messages = True
        if sending:
            self._state.is_sending = True
        if not preserve_messages:
            self._render()

        logger.info(
            "Presenter._run_task starting task=%s "
            "(loading_conversations=%s loading_messages=%s sending=%s)",
            task_name,
            loading_conversations,
            loading_messages,
            sending,
        )

        worker = TaskWorker(operation)
        logger.info("_run_task: worker created task=%s", task_name)

        thread = QThread(self._thread_host)
        logger.info("_run_task: thread created task=%s", task_name)

        worker.moveToThread(thread)
        logger.info("_run_task: worker moved to thread task=%s", task_name)

        self._workers.append(worker)
        self._threads.append(thread)

        def _clear_flags() -> None:
            if not self._view_is_alive():
                return
            self._state.is_loading_conversations = False
            self._state.is_loading_messages = False
            if not sending and not preserve_sending:
                self._state.is_sending = False
                self._render()

        failure_handler = on_failure or self._handle_task_failed

        def _release_task() -> None:
            logger.info("thread finished task=%s", task_name)
            if worker in self._workers:
                self._workers.remove(worker)
            if thread in self._threads:
                self._threads.remove(thread)
            if finisher in self._task_finishers:
                self._task_finishers.remove(finisher)

        finisher = TaskFinisher(
            worker=worker,
            thread=thread,
            on_success=on_success,
            on_failure=failure_handler,
            clear_flags=_clear_flags,
            task_name=task_name,
            parent=self._thread_host,
        )
        self._task_finishers.append(finisher)
        thread.finished.connect(_release_task, Qt.ConnectionType.QueuedConnection)

        def _on_thread_started() -> None:
            logger.info("thread.started emitted task=%s", task_name)

        thread.started.connect(_on_thread_started)
        connect_worker_lifecycle(thread=thread, worker=worker, finisher=finisher)

        logger.info("_run_task: signals connected task=%s", task_name)

        logger.info("_run_task: calling thread.start() task=%s", task_name)
        thread.start()

    def _run_stream_task(
        self,
        *,
        stream_operation,
        fallback_operation,
        on_success,
        on_failure,
        on_token,
        task_name: str,
    ) -> None:
        """Run an SSE stream on a worker thread with a non-stream fallback."""
        if not self._view_is_alive():
            return

        worker = StreamTaskWorker(stream_operation, fallback_operation)
        thread = QThread(self._thread_host)
        worker.moveToThread(thread)
        self._workers.append(worker)
        self._threads.append(thread)

        def _clear_flags() -> None:
            if not self._view_is_alive():
                return
            self._state.is_loading_conversations = False
            self._state.is_loading_messages = False

        def _release_task() -> None:
            logger.info("thread finished task=%s", task_name)
            if worker in self._workers:
                self._workers.remove(worker)
            if thread in self._threads:
                self._threads.remove(thread)
            if finisher in self._task_finishers:
                self._task_finishers.remove(finisher)

        finisher = TaskFinisher(
            worker=worker,
            thread=thread,
            on_success=on_success,
            on_failure=on_failure,
            clear_flags=_clear_flags,
            task_name=task_name,
            on_token=on_token,
            parent=self._thread_host,
        )
        self._task_finishers.append(finisher)
        thread.finished.connect(_release_task, Qt.ConnectionType.QueuedConnection)
        connect_worker_lifecycle(
            thread=thread,
            worker=worker,
            finisher=finisher,
        )
        thread.start()

    def _handle_task_failed(self, message: str) -> None:
        if not self._view_is_alive():
            return
        if not should_surface_error_message(message):
            return
        logger.warning("Presenter task failed: %s", message)
        self._state.error_message = message
        self._render()

    def save_generated_outfit(self, generated_outfit: dict[str, Any]) -> None:
        """Persist an Adèle-generated outfit to the user's saved outfits."""
        item_ids = [str(item_id) for item_id in (generated_outfit.get("item_ids") or [])]
        signature = self._outfit_signature(item_ids)
        if not signature:
            self._state.error_message = "This outfit has no wardrobe items to save."
            self._render()
            return
        if signature in self._state.saved_outfit_signatures:
            self._state.toast_message = "This outfit is already in My Outfits."
            self._render()
            return
        if self._state.saving_outfit_signature == signature:
            return

        self._state.saving_outfit_signature = signature
        self._state.error_message = None
        self._render()

        occasion = generated_outfit.get("occasion")
        style_label = generated_outfit.get("style_family") or generated_outfit.get("style_label")
        color_strategy = generated_outfit.get("dominant_palette")
        stylist_notes = generated_outfit.get("stylist_notes")
        name = str(generated_outfit.get("name") or "").strip()
        if not name:
            name = "Adèle look"
            if occasion:
                name = f"Adèle {str(occasion).replace('_', ' ').title()} look"

        def operation() -> dict[str, Any]:
            return self.model.save_generated_outfit(
                name=name,
                clothing_item_ids=item_ids,
                occasion=str(occasion) if occasion else None,
                style_label=str(style_label) if style_label else None,
                color_strategy=str(color_strategy) if color_strategy else None,
                description=str(stylist_notes) if stylist_notes else None,
                conversation_id=self._state.active_conversation_id,
            )

        def on_success(outfit: dict[str, Any]) -> None:
            if not self._view_is_alive():
                return
            normalized = self._normalize_outfit(outfit)
            self._state.outfits_by_id[str(normalized["id"])] = normalized
            self._state.saved_outfit_signatures.add(signature)
            self._state.saving_outfit_signature = None
            self._state.toast_message = "Saved to My Outfits."
            self._state.error_message = None
            self._render()
            if self._outfit_saved_listener is not None:
                self._outfit_saved_listener(normalized)

        def on_failure(message: str) -> None:
            if not self._view_is_alive():
                return
            self._state.saving_outfit_signature = None
            self._state.error_message = message or "Could not save this outfit. Please try again."
            self._render()

        self._run_task(
            operation=operation,
            on_success=on_success,
            on_failure=on_failure,
            task_name="save_generated_outfit",
        )

    def _collect_saved_outfit_signatures(self) -> set[tuple[str, ...]]:
        signatures: set[tuple[str, ...]] = set()
        for outfit in self._state.outfits_by_id.values():
            item_ids = [
                str(item.get("id"))
                for item in (outfit.get("items") or outfit.get("clothing_items") or [])
                if item.get("id")
            ]
            signature = self._outfit_signature(item_ids)
            if signature:
                signatures.add(signature)
        return signatures

    @staticmethod
    def _outfit_signature(item_ids: list[str]) -> tuple[str, ...]:
        cleaned = sorted({item_id for item_id in item_ids if item_id})
        return tuple(cleaned)

    def _render(self) -> None:
        if not self._view_is_alive():
            return
        self._sync_clarification_state()
        self.view.render_state(self._state)

    def _sync_clarification_state(self) -> None:
        """Compute intent-aware follow-up choices for future chip rendering."""
        if self._state.is_sending:
            self._state.clarification_field = None
            self._state.clarification_choices = []
            return
        last_assistant = next(
            (message for message in reversed(self._state.messages) if message.role == "assistant"),
            None,
        )
        if last_assistant is None or last_assistant.status in {
            MESSAGE_STATUS_THINKING,
            MESSAGE_STATUS_STREAMING,
            MESSAGE_STATUS_ERROR,
        }:
            self._state.clarification_field = None
            self._state.clarification_choices = []
            return

        payload = last_assistant.structured_payload or {}
        structured_choices = follow_up_choices_from_payload(payload)
        clarification_field = payload.get("clarification_field")
        active_intent = str(
            payload.get("active_intent")
            or getattr(self, "_active_intent", None)
            or self._state.active_intent
            or ""
        )
        if active_intent:
            self._state.active_intent = active_intent

        if structured_choices:
            self._state.clarification_field = CLARIFICATION_FOLLOW_UP
            self._state.clarification_choices = list(structured_choices)
            return

        if clarification_field:
            self._state.clarification_field = str(clarification_field)
            self._state.clarification_choices = list(choices_for_field(str(clarification_field)))
            return

        if last_assistant.structured_payload and last_assistant.structured_payload.get(
            "generated_outfit"
        ):
            intent_choices = suggestions_for_intent(active_intent or "outfit_recommendation")
            if intent_choices:
                self._state.clarification_field = CLARIFICATION_FOLLOW_UP
                self._state.clarification_choices = list(intent_choices)
                return
            self._state.clarification_field = None
            self._state.clarification_choices = []
            return

        inferred_field = infer_pending_clarification_field(last_assistant.content)
        if inferred_field:
            self._state.clarification_field = inferred_field
            self._state.clarification_choices = list(choices_for_field(inferred_field))
            return

        intent_choices = suggestions_for_intent(active_intent)
        if intent_choices and last_assistant.status == MESSAGE_STATUS_COMPLETE:
            self._state.clarification_field = CLARIFICATION_FOLLOW_UP
            self._state.clarification_choices = list(intent_choices)
            return

        self._state.clarification_field = None
        self._state.clarification_choices = []
