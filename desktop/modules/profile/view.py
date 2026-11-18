"""Profile desktop view."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
    QFileDialog,
)
from shared.base import BaseView
from shared.widgets.inputs import PasswordInput

PROFILE_QSS_PATH = Path(__file__).with_name("profile.qss")

GENDER_OPTIONS = [
    "Female",
    "Male",
    "Non-binary",
    "Prefer not to say",
]


def _qss() -> str:
    return PROFILE_QSS_PATH.read_text(encoding="utf-8")


_ENGLISH_MONTHS = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


def _format_member_since(value: str | None) -> str:
    if not value:
        return "Member since recently"
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        month = _ENGLISH_MONTHS[parsed.month - 1]
        return f"Member since {month} {parsed.day}, {parsed.year}"
    except ValueError:
        return "Member since recently"


def _paint_contained_pixmap(
    painter: QPainter,
    width: int,
    height: int,
    pixmap: QPixmap,
    padding: int = 8,
) -> None:
    if pixmap.isNull():
        return
    inner_width = max(1, width - padding * 2)
    inner_height = max(1, height - padding * 2)
    scaled = pixmap.scaled(
        inner_width,
        inner_height,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    x = padding + (inner_width - scaled.width()) // 2
    y = padding + (inner_height - scaled.height()) // 2
    painter.drawPixmap(x, y, scaled)


class _AvatarFrame(QFrame):
    """Profile photo with contained image rendering."""

    def __init__(self) -> None:
        super().__init__()
        self._pixmap: QPixmap | None = None
        self._initial = "A"
        self.setObjectName("profileAvatar")
        self.setFixedSize(132, 132)

    def set_photo(self, pixmap: QPixmap | None, initial: str) -> None:
        self._pixmap = pixmap
        self._initial = initial[:1].upper() or "A"
        self.update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        if self._pixmap and not self._pixmap.isNull():
            _paint_contained_pixmap(painter, self.width(), self.height(), self._pixmap)
            return

        painter.setPen(Qt.PenStyle.NoPen)
        font = painter.font()
        font.setPointSize(34)
        font.setFamily("Georgia")
        painter.setFont(font)
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._initial)


class _ProfileCard(QFrame):
    """Card container matching the React profile card layout."""

    def __init__(self, eyebrow: str, title: str) -> None:
        super().__init__()
        self.setObjectName("profileCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(22)

        header = QVBoxLayout()
        header.setSpacing(6)
        kicker = QLabel(eyebrow)
        kicker.setObjectName("profileCardKicker")
        heading = QLabel(title)
        heading.setObjectName("profileCardTitle")
        header.addWidget(kicker)
        header.addWidget(heading)
        layout.addLayout(header)

        self.body = QVBoxLayout()
        self.body.setSpacing(18)
        layout.addLayout(self.body)


class ProfileView(BaseView):
    """Desktop profile screen."""

    route_name = "profile"
    page_title = "Profile"

    save_profile_requested = Signal(dict)
    change_password_requested = Signal(dict)
    avatar_upload_requested = Signal(object)
    avatar_remove_requested = Signal()

    def __init__(self) -> None:
        super().__init__()
        self._media_url_resolver: Callable[[str | None], str | None] = lambda _path: None
        self._media_loader: Callable[[str], bytes] = lambda _url: b""
        self._content_host: QWidget | None = None
        self._personal_card: _ProfileCard | None = None
        self._security_card: _ProfileCard | None = None

        self.setObjectName("profileView")
        self.setStyleSheet(_qss())
        self._build()

    def set_loading(self, is_loading: bool) -> None:
        self._loading_state.setVisible(is_loading)
        self._content_host.setVisible(not is_loading)

    def set_saving_profile(self, is_saving: bool) -> None:
        self._save_profile_button.setDisabled(is_saving)
        self._save_profile_button.setText(
            "Saving..." if is_saving else "Save Information"
        )

    def set_changing_password(self, is_changing: bool) -> None:
        self._change_password_button.setDisabled(is_changing)
        self._change_password_button.setText(
            "Updating..." if is_changing else "Change Password"
        )

    def set_avatar_loading(self, is_loading: bool) -> None:
        self._upload_photo_button.setDisabled(is_loading)
        self._remove_photo_button.setDisabled(is_loading)

    def show_page_error(self, message: str) -> None:
        self._page_error.setText(message)
        self._page_error.show()
        self._content_host.hide()
        self._loading_state.hide()

    def show_banner_error(self, message: str) -> None:
        self._banner_error.setText(message)
        self._banner_error.show()

    def clear_banner_error(self) -> None:
        self._banner_error.clear()
        self._banner_error.hide()

    def clear_page_error(self) -> None:
        self._page_error.clear()
        self._page_error.hide()
        self.clear_banner_error()

    def show_profile_error(self, message: str) -> None:
        self._profile_error.setText(message)
        self._profile_error.show()
        self._profile_success.hide()

    def show_profile_success(self, message: str) -> None:
        self._profile_success.setText(message)
        self._profile_success.show()
        self._profile_error.hide()

    def clear_profile_feedback(self) -> None:
        self._profile_error.hide()
        self._profile_success.hide()

    def show_password_error(self, message: str) -> None:
        self._password_error.setText(message)
        self._password_error.show()
        self._password_success.hide()

    def show_password_success(self, message: str) -> None:
        self._password_success.setText(message)
        self._password_success.show()
        self._password_error.hide()

    def clear_password_feedback(self) -> None:
        self._password_error.hide()
        self._password_success.hide()

    def clear_password_fields(self) -> None:
        self._current_password.clear()
        self._new_password.clear()
        self._confirm_password.clear()

    def render_profile(
        self,
        user: dict[str, Any],
        form_values: dict[str, str],
        media_url_resolver,
        media_loader,
    ) -> None:
        self._media_url_resolver = media_url_resolver
        self._media_loader = media_loader
        self.clear_page_error()
        self._content_host.show()

        display_name = f"{form_values['first_name']} {form_values['last_name']}".strip()
        if not display_name:
            display_name = str(user.get("display_name") or user.get("email") or "Assorté")

        self._display_name_label.setText(display_name)
        self._email_meta_label.setText(str(form_values.get("email") or user.get("email") or ""))
        self._member_since_label.setText(_format_member_since(str(user.get("created_at") or "")))

        city = form_values.get("city", "").strip()
        if city:
            self._city_meta_label.setText(city)
            self._city_meta_label.show()
        else:
            self._city_meta_label.hide()

        self._first_name_input.setText(form_values.get("first_name", ""))
        self._last_name_input.setText(form_values.get("last_name", ""))
        self._email_input.setText(form_values.get("email", ""))
        self._phone_input.setText(form_values.get("phone", ""))
        self._birth_date_input.setText(form_values.get("birth_date", ""))
        self._address_input.setText(form_values.get("address", ""))
        self._city_input.setText(form_values.get("city", ""))
        self._postal_code_input.setText(form_values.get("postal_code", ""))
        self._set_combo_value(self._gender_combo, form_values.get("gender", ""))

        pixmap = self._load_avatar_pixmap(user.get("avatar_url"))
        initial = display_name[0].upper() if display_name else "A"
        self._avatar.set_photo(pixmap, initial)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        scroll = QScrollArea()
        scroll.setObjectName("profileScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(scroll)

        page = QWidget()
        page.setObjectName("profilePage")
        scroll.setWidget(page)
        page_layout = QVBoxLayout(page)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.setSpacing(24)

        self._page_error = QLabel()
        self._page_error.setObjectName("pageError")
        self._page_error.hide()
        page_layout.addWidget(self._page_error)

        self._loading_state = self._build_loading_state()
        page_layout.addWidget(self._loading_state)

        self._content_host = QWidget()
        self._content_host.setObjectName("profileContent")
        content_layout = QVBoxLayout(self._content_host)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(24)
        self._banner_error = QLabel()
        self._banner_error.setObjectName("pageError")
        self._banner_error.hide()
        content_layout.addWidget(self._banner_error)
        content_layout.addWidget(self._build_header())
        content_layout.addWidget(self._build_personal_card())
        content_layout.addWidget(self._build_security_card())
        page_layout.addWidget(self._content_host)

        self._loading_state.hide()

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("profileHeader")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(34, 34, 34, 34)
        layout.setSpacing(34)

        photo_column = QVBoxLayout()
        photo_column.setSpacing(14)
        self._avatar = _AvatarFrame()
        photo_actions = QHBoxLayout()
        photo_actions.setSpacing(10)
        self._upload_photo_button = QPushButton("Upload")
        self._upload_photo_button.setObjectName("secondaryButton")
        self._upload_photo_button.clicked.connect(self._browse_avatar)
        self._remove_photo_button = QPushButton("Remove")
        self._remove_photo_button.setObjectName("ghostButton")
        self._remove_photo_button.clicked.connect(self.avatar_remove_requested.emit)
        photo_actions.addWidget(self._upload_photo_button)
        photo_actions.addWidget(self._remove_photo_button)
        photo_column.addWidget(self._avatar, alignment=Qt.AlignmentFlag.AlignHCenter)
        photo_column.addLayout(photo_actions)
        layout.addLayout(photo_column)

        identity = QVBoxLayout()
        identity.setSpacing(14)
        kicker = QLabel("Profile")
        kicker.setObjectName("profileKicker")
        self._display_name_label = QLabel("Assorté Member")
        self._display_name_label.setObjectName("profileDisplayName")
        self._display_name_label.setWordWrap(True)
        meta = QVBoxLayout()
        meta.setSpacing(8)
        self._email_meta_label = QLabel("")
        self._email_meta_label.setObjectName("profileMeta")
        self._member_since_label = QLabel("")
        self._member_since_label.setObjectName("profileMeta")
        self._city_meta_label = QLabel("")
        self._city_meta_label.setObjectName("profileMeta")
        meta.addWidget(self._email_meta_label)
        meta.addWidget(self._member_since_label)
        meta.addWidget(self._city_meta_label)
        badge = QLabel("Assorté Member")
        badge.setObjectName("profileBadge")
        identity.addWidget(kicker)
        identity.addWidget(self._display_name_label)
        identity.addLayout(meta)
        identity.addWidget(badge, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addLayout(identity, stretch=1)

        actions = QVBoxLayout()
        actions.setSpacing(10)
        edit_info = QPushButton("Edit Info")
        edit_info.setObjectName("quickActionButton")
        edit_info.clicked.connect(
            lambda: self._scroll_to_card(self._personal_card)
        )
        security = QPushButton("Security")
        security.setObjectName("quickActionButton")
        security.clicked.connect(
            lambda: self._scroll_to_card(self._security_card)
        )
        actions.addWidget(edit_info)
        actions.addWidget(security)
        layout.addLayout(actions)
        return header

    def _build_personal_card(self) -> _ProfileCard:
        card = _ProfileCard("Personal", "Personal Information")
        self._personal_card = card

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(16)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        self._first_name_input = self._profile_input()
        self._last_name_input = self._profile_input()
        self._email_input = self._profile_input()
        self._phone_input = self._profile_input()
        self._birth_date_input = self._profile_input("YYYY-MM-DD")
        self._gender_combo = QComboBox()
        self._gender_combo.setObjectName("profileInput")
        self._gender_combo.addItem("Select gender", "")
        for option in GENDER_OPTIONS:
            self._gender_combo.addItem(option, option)
        self._address_input = self._profile_input()
        self._city_input = self._profile_input()
        self._postal_code_input = self._profile_input()

        fields = [
            ("First Name", self._first_name_input),
            ("Last Name", self._last_name_input),
            ("Email", self._email_input),
            ("Phone", self._phone_input),
            ("Birth Date", self._birth_date_input),
            ("Gender", self._gender_combo),
            ("Address", self._address_input),
            ("City", self._city_input),
            ("Postal Code", self._postal_code_input),
        ]
        for index, (label, widget) in enumerate(fields):
            row = (index // 2) * 2
            column = index % 2
            grid.addWidget(self._field_label(label), row, column)
            grid.addWidget(widget, row + 1, column)

        card.body.addLayout(grid)

        self._profile_error = QLabel()
        self._profile_error.setObjectName("fieldError")
        self._profile_error.hide()
        self._profile_success = QLabel()
        self._profile_success.setObjectName("fieldSuccess")
        self._profile_success.hide()
        card.body.addWidget(self._profile_error)
        card.body.addWidget(self._profile_success)

        self._save_profile_button = QPushButton("Save Information")
        self._save_profile_button.setObjectName("primaryButton")
        self._save_profile_button.clicked.connect(self._submit_profile)
        card.body.addWidget(
            self._save_profile_button,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        return card

    def _build_security_card(self) -> _ProfileCard:
        card = _ProfileCard("Security", "Change Password")
        self._security_card = card

        self._current_password = PasswordInput()
        self._new_password = PasswordInput()
        self._confirm_password = PasswordInput()
        for widget in [self._current_password, self._new_password, self._confirm_password]:
            widget.setObjectName("profileInput")

        card.body.addWidget(self._field_label("Current Password"))
        card.body.addWidget(self._current_password)
        card.body.addWidget(self._field_label("New Password"))
        card.body.addWidget(self._new_password)
        card.body.addWidget(self._field_label("Confirm Password"))
        card.body.addWidget(self._confirm_password)

        self._password_error = QLabel()
        self._password_error.setObjectName("fieldError")
        self._password_error.hide()
        self._password_success = QLabel()
        self._password_success.setObjectName("fieldSuccess")
        self._password_success.hide()
        card.body.addWidget(self._password_error)
        card.body.addWidget(self._password_success)

        self._change_password_button = QPushButton("Change Password")
        self._change_password_button.setObjectName("primaryButton")
        self._change_password_button.clicked.connect(self._submit_password)
        card.body.addWidget(
            self._change_password_button,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )
        return card

    def _build_loading_state(self) -> QWidget:
        host = QFrame()
        host.setObjectName("profileSkeleton")
        layout = QVBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(24)

        header = QFrame()
        header.setObjectName("skeletonBlock")
        header.setFixedHeight(220)
        layout.addWidget(header)

        for _ in range(2):
            block = QFrame()
            block.setObjectName("skeletonBlock")
            block.setFixedHeight(360)
            layout.addWidget(block)
        return host

    def _profile_input(self, placeholder: str = "") -> QLineEdit:
        field = QLineEdit()
        field.setObjectName("profileInput")
        field.setPlaceholderText(placeholder)
        field.setMinimumHeight(48)
        field.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        return field

    def _field_label(self, text: str) -> QLabel:
        label = QLabel(text)
        label.setObjectName("profileFieldLabel")
        return label

    def _submit_profile(self) -> None:
        self.clear_profile_feedback()
        first_name = self._first_name_input.text().strip()
        email = self._email_input.text().strip()

        if not first_name:
            self.show_profile_error("First name is required.")
            return
        if "@" not in email:
            self.show_profile_error("Enter a valid email address.")
            return

        self.save_profile_requested.emit(
            {
                "first_name": first_name,
                "last_name": self._last_name_input.text().strip(),
                "email": email,
                "phone": self._phone_input.text().strip(),
                "birth_date": self._birth_date_input.text().strip(),
                "gender": self._gender_combo.currentData() or "",
                "address": self._address_input.text().strip(),
                "city": self._city_input.text().strip(),
                "postal_code": self._postal_code_input.text().strip(),
            }
        )

    def _submit_password(self) -> None:
        self.clear_password_feedback()
        current_password = self._current_password.text()
        new_password = self._new_password.text()
        confirm_password = self._confirm_password.text()

        if not current_password:
            self.show_password_error("Current password is required.")
            return
        if len(new_password) < 8:
            self.show_password_error("New password must be at least 8 characters.")
            return
        if new_password != confirm_password:
            self.show_password_error("Passwords do not match.")
            return

        self.change_password_requested.emit(
            {
                "current_password": current_password,
                "new_password": new_password,
            }
        )

    def _browse_avatar(self) -> None:
        filename, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Select profile photo",
            "",
            "Images (*.jpg *.jpeg *.png *.webp)",
        )
        if filename:
            self.avatar_upload_requested.emit(Path(filename))

    def _scroll_to_card(self, card: _ProfileCard | None) -> None:
        if card is None:
            return
        scroll = self.findChild(QScrollArea, "profileScroll")
        if scroll is not None:
            scroll.ensureWidgetVisible(card, 24, 24)

    def _load_avatar_pixmap(self, avatar_path: str | None) -> QPixmap | None:
        media_url = self._media_url_resolver(avatar_path)
        if not media_url:
            return None
        try:
            content = self._media_loader(media_url)
        except Exception:
            return None
        pixmap = QPixmap()
        if not pixmap.loadFromData(content):
            return None
        return pixmap

    @staticmethod
    def _set_combo_value(combo: QComboBox, value: str) -> None:
        if not value:
            combo.setCurrentIndex(0)
            return
        index = combo.findData(value)
        combo.setCurrentIndex(index if index >= 0 else 0)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        title_size = 42 if self.width() < 760 else 54 if self.width() < 980 else 62
        self._display_name_label.setStyleSheet(
            f"font-size: {title_size}px; line-height: 0.95;"
        )
