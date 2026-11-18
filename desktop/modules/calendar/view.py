"""Calendar desktop view."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from modules.calendar.event_dialog import CreateEventDialog
from shared.base import BaseView
from shared.widgets import ErrorBanner
from shared.widgets.buttons import PrimaryButton, SecondaryButton
from shared.widgets.page_header import PageHeader

CALENDAR_QSS_PATH = Path(__file__).with_name("calendar.qss")


class CalendarView(BaseView):
    """Upcoming wardrobe events."""

    route_name = "calendar"
    page_title = "Calendar"

    create_event_requested = Signal()
    generate_outfit_requested = Signal(dict)
    view_outfit_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("calendarView")
        if CALENDAR_QSS_PATH.exists():
            self.setStyleSheet(CALENDAR_QSS_PATH.read_text(encoding="utf-8"))
        self._events_layout = QVBoxLayout()
        self._events_layout.setContentsMargins(0, 0, 0, 0)
        self._events_layout.setSpacing(12)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 32)
        root.setSpacing(20)

        header_row = QHBoxLayout()
        header_row.setSpacing(16)
        header = PageHeader("Calendar", "Your upcoming plans and linked looks.")
        header_row.addWidget(header, stretch=1)
        self._new_event_button = SecondaryButton("New Event")
        self._new_event_button.setObjectName("calendarNewEventButton")
        self._new_event_button.clicked.connect(self.create_event_requested.emit)
        header_row.addWidget(self._new_event_button, alignment=Qt.AlignmentFlag.AlignTop)
        root.addLayout(header_row)

        self._error_banner = ErrorBanner()
        self._error_banner.hide()
        root.addWidget(self._error_banner)

        scroll = QScrollArea()
        scroll.setObjectName("calendarScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        host.setLayout(self._events_layout)
        scroll.setWidget(host)
        root.addWidget(scroll, stretch=1)

    def set_loading(self, is_loading: bool) -> None:
        self._new_event_button.setEnabled(not is_loading)

    def show_error(self, message: str) -> None:
        self._error_banner.show_message(message)

    def clear_error(self) -> None:
        self._error_banner.clear_message()

    def open_create_event_dialog(self, outfits: list[dict[str, Any]]) -> dict[str, Any] | None:
        dialog = CreateEventDialog(outfits, parent=self)
        if dialog.exec() != CreateEventDialog.DialogCode.Accepted:
            return None
        return dialog.payload()

    def set_events(self, events: list[dict[str, Any]]) -> None:
        while self._events_layout.count():
            item = self._events_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        if not events:
            self._events_layout.addWidget(self._build_empty_state())
            self._events_layout.addStretch(1)
            return

        for event in events:
            self._events_layout.addWidget(self._build_event_card(event))
        self._events_layout.addStretch(1)

    def _build_empty_state(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("calendarEmptyState")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(24, 56, 24, 56)
        layout.setSpacing(16)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("No upcoming events yet")
        title.setObjectName("calendarEmptyTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message = QLabel(
            "Plan your next occasion and link a look — or let Adèle build one for you."
        )
        message.setObjectName("calendarEmptyText")
        message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message.setWordWrap(True)

        create_button = PrimaryButton("Create Event")
        create_button.setObjectName("calendarCreateEventButton")
        create_button.clicked.connect(self.create_event_requested.emit)

        layout.addWidget(title)
        layout.addWidget(message)
        layout.addWidget(create_button, alignment=Qt.AlignmentFlag.AlignCenter)
        return panel

    def _build_event_card(self, event: dict[str, Any]) -> QFrame:
        card = QFrame()
        card.setObjectName("calendarEventCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(8)

        date_label = QLabel(str(event.get("date_label") or event.get("starts_at") or "Upcoming"))
        date_label.setObjectName("calendarEventDate")
        title = QLabel(str(event.get("title") or "Event"))
        title.setObjectName("calendarEventTitle")

        meta_parts = [str(event.get("occasion") or "")]
        if event.get("location"):
            meta_parts.append(str(event["location"]))
        if event.get("dress_code"):
            meta_parts.append(str(event["dress_code"]))
        meta = QLabel(" · ".join(part for part in meta_parts if part))
        meta.setObjectName("calendarEventMeta")
        meta.setWordWrap(True)

        outfit_row = QHBoxLayout()
        outfit_row.setSpacing(12)
        linked_name = event.get("linked_outfit_name")
        outfit_id = event.get("outfit_id")
        if linked_name:
            outfit_label = QLabel(f"Look: {linked_name}")
            outfit_label.setObjectName("calendarEventOutfit")
            outfit_row.addWidget(outfit_label, stretch=1)
            if outfit_id:
                view_button = SecondaryButton("View Outfit")
                view_button.setObjectName("calendarViewOutfitButton")
                view_button.clicked.connect(
                    lambda _checked=False, oid=str(outfit_id): self.view_outfit_requested.emit(oid)
                )
                outfit_row.addWidget(view_button)
        else:
            placeholder = QLabel("No outfit linked yet")
            placeholder.setObjectName("calendarEventOutfitPending")
            outfit_row.addWidget(placeholder, stretch=1)
            generate_button = PrimaryButton("Generate Outfit")
            generate_button.setObjectName("calendarGenerateOutfitButton")
            generate_button.clicked.connect(
                lambda _checked=False, payload=dict(event): self.generate_outfit_requested.emit(payload)
            )
            outfit_row.addWidget(generate_button)

        layout.addWidget(date_label)
        layout.addWidget(title)
        layout.addWidget(meta)
        if event.get("notes"):
            notes = QLabel(str(event["notes"]))
            notes.setObjectName("calendarEventNotes")
            notes.setWordWrap(True)
            layout.addWidget(notes)
        layout.addLayout(outfit_row)
        return card
