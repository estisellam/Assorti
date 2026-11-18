"""Create-event modal for the calendar module."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import QDate, QTime, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from shared.widgets.buttons import PrimaryButton, SecondaryButton
from shared.locale import apply_english_locale_to_date_edit, apply_english_locale_to_time_edit

CALENDAR_QSS_PATH = Path(__file__).with_name("calendar.qss")

OCCASION_OPTIONS: tuple[str, ...] = (
    "Everyday",
    "Work",
    "Evening",
    "Formal",
    "Travel",
    "Weekend",
)

DRESS_CODE_OPTIONS: tuple[str, ...] = (
    "Casual",
    "Smart Casual",
    "Business",
    "Cocktail",
    "Black Tie",
    "Creative",
)


class CreateEventDialog(QDialog):
    """Modal dialog for creating a wardrobe calendar event."""

    def __init__(
        self,
        outfits: list[dict[str, Any]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("calendarEventDialog")
        self.setWindowTitle("New Event")
        self.setMinimumWidth(640)
        self.setMaximumWidth(760)
        if CALENDAR_QSS_PATH.exists():
            self.setStyleSheet(CALENDAR_QSS_PATH.read_text(encoding="utf-8"))
        self._outfits = outfits
        self._build()

    def payload(self) -> dict[str, Any] | None:
        """Return validated payload or None when required fields are missing."""
        title = self._title_input.text().strip()
        occasion = self._occasion_combo.currentText().strip()
        if not title:
            self._title_error.show()
            self._title_input.setFocus()
            return None
        if not occasion or occasion == "Select occasion":
            self._occasion_error.show()
            self._occasion_combo.setFocus()
            return None

        self._title_error.hide()
        self._occasion_error.hide()

        qdate = self._date_input.date()
        all_day = not self._include_time_check.isChecked()
        if all_day:
            starts_at = datetime(
                qdate.year(),
                qdate.month(),
                qdate.day(),
                12,
                0,
            )
        else:
            qtime = self._time_input.time()
            starts_at = datetime(
                qdate.year(),
                qdate.month(),
                qdate.day(),
                qtime.hour(),
                qtime.minute(),
            )

        outfit_id = self._outfit_combo.currentData()
        return {
            "title": title,
            "starts_at": starts_at.isoformat(),
            "all_day": all_day,
            "occasion": occasion,
            "location": self._location_input.text().strip() or None,
            "dress_code": self._dress_code_combo.currentData(),
            "notes": self._notes_input.toPlainText().strip() or None,
            "outfit_id": outfit_id,
        }

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setObjectName("calendarModalHeader")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(28, 26, 28, 18)
        header_layout.setSpacing(6)
        kicker = QLabel("Plan")
        kicker.setObjectName("calendarModalKicker")
        title = QLabel("New Event")
        title.setObjectName("calendarModalTitle")
        subtitle = QLabel("Capture the occasion — Adèle can style the look when you are ready.")
        subtitle.setObjectName("calendarModalSubtitle")
        subtitle.setWordWrap(True)
        header_layout.addWidget(kicker)
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        root.addWidget(header)

        scroll = QScrollArea()
        scroll.setObjectName("calendarModalScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        form_host = QWidget()
        form_host.setObjectName("calendarModalForm")
        form = QVBoxLayout(form_host)
        form.setContentsMargins(28, 8, 28, 24)
        form.setSpacing(18)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)

        self._title_input = QLineEdit()
        self._title_input.setObjectName("calendarModalInput")
        self._title_input.setPlaceholderText("Dinner with clients")
        self._title_error = QLabel("Title is required.")
        self._title_error.setObjectName("calendarFieldError")
        self._title_error.hide()

        self._date_input = QDateEdit()
        self._date_input.setObjectName("calendarModalInput")
        self._date_input.setCalendarPopup(True)
        self._date_input.setDisplayFormat("MMM d, yyyy")
        apply_english_locale_to_date_edit(self._date_input)
        self._date_input.setDate(QDate.currentDate())

        self._include_time_check = QCheckBox("Include time")
        self._include_time_check.setObjectName("calendarModalCheck")
        self._time_input = QTimeEdit()
        self._time_input.setObjectName("calendarModalInput")
        self._time_input.setDisplayFormat("h:mm AP")
        apply_english_locale_to_time_edit(self._time_input)
        self._time_input.setTime(QTime(19, 0))
        self._time_input.setEnabled(False)
        self._include_time_check.toggled.connect(self._time_input.setEnabled)

        self._occasion_combo = QComboBox()
        self._occasion_combo.setObjectName("calendarModalInput")
        self._occasion_combo.addItem("Select occasion")
        for option in OCCASION_OPTIONS:
            self._occasion_combo.addItem(option)
        self._occasion_error = QLabel("Occasion is required.")
        self._occasion_error.setObjectName("calendarFieldError")
        self._occasion_error.hide()

        self._location_input = QLineEdit()
        self._location_input.setObjectName("calendarModalInput")
        self._location_input.setPlaceholderText("Optional location")

        self._dress_code_combo = QComboBox()
        self._dress_code_combo.setObjectName("calendarModalInput")
        self._dress_code_combo.addItem("No dress code", None)
        for option in DRESS_CODE_OPTIONS:
            self._dress_code_combo.addItem(option, option)

        self._outfit_combo = QComboBox()
        self._outfit_combo.setObjectName("calendarModalInput")
        self._outfit_combo.addItem("No linked outfit", None)
        for outfit in self._outfits:
            outfit_id = outfit.get("id")
            if outfit_id is None:
                continue
            label = str(outfit.get("name") or "Saved look")
            self._outfit_combo.addItem(label, str(outfit_id))

        self._notes_input = QTextEdit()
        self._notes_input.setObjectName("calendarModalTextArea")
        self._notes_input.setPlaceholderText("Optional notes — mood, guests, constraints…")
        self._notes_input.setFixedHeight(96)

        grid.addWidget(self._field("Title", self._title_input, self._title_error), 0, 0, 1, 2)
        grid.addWidget(self._field("Date", self._date_input), 1, 0)
        time_host = QWidget()
        time_layout = QVBoxLayout(time_host)
        time_layout.setContentsMargins(0, 0, 0, 0)
        time_layout.setSpacing(8)
        time_layout.addWidget(self._include_time_check)
        time_layout.addWidget(self._time_input)
        grid.addWidget(self._field("Time", time_host), 1, 1)
        grid.addWidget(
            self._field("Occasion", self._occasion_combo, self._occasion_error),
            2,
            0,
        )
        grid.addWidget(self._field("Dress code", self._dress_code_combo), 2, 1)
        grid.addWidget(self._field("Location", self._location_input), 3, 0, 1, 2)
        grid.addWidget(self._field("Linked outfit", self._outfit_combo), 4, 0, 1, 2)
        grid.addWidget(self._field("Notes", self._notes_input), 5, 0, 1, 2)
        form.addLayout(grid)
        scroll.setWidget(form_host)
        root.addWidget(scroll, stretch=1)

        footer = QFrame()
        footer.setObjectName("calendarModalFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(28, 16, 28, 24)
        footer_layout.addStretch(1)
        cancel = SecondaryButton("Cancel")
        cancel.clicked.connect(self.reject)
        save = PrimaryButton("Save Event")
        save.clicked.connect(self._submit)
        footer_layout.addWidget(cancel)
        footer_layout.addWidget(save)
        root.addWidget(footer)

    def _submit(self) -> None:
        if self.payload() is not None:
            self.accept()

    @staticmethod
    def _field(
        label: str,
        widget: QWidget,
        error: QLabel | None = None,
    ) -> QWidget:
        host = QWidget()
        host.setObjectName("calendarModalField")
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        caption = QLabel(label)
        caption.setObjectName("calendarModalLabel")
        layout.addWidget(caption)
        layout.addWidget(widget)
        if error is not None:
            layout.addWidget(error)
        return host
