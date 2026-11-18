"""Authenticated desktop main window shell."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QPointF, Qt, QRectF, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.api_client import ApiClient
from core.auth_session import AuthSession
from core.navigation import NavigationManager
from modules.analytics.model import AnalyticsModel
from modules.analytics.presenter import AnalyticsPresenter
from modules.analytics.view import AnalyticsView
from modules.calendar.model import CalendarModel
from modules.calendar.presenter import CalendarPresenter
from modules.calendar.view import CalendarView
from modules.dashboard.model import DashboardModel
from modules.dashboard.presenter import DashboardPresenter
from modules.dashboard.view import DashboardView
from modules.outfits.model import OutfitsModel
from modules.outfits.presenter import OutfitsPresenter
from modules.outfits.view import OutfitsView
from modules.profile.model import ProfileModel
from modules.profile.presenter import ProfilePresenter
from modules.profile.view import ProfileView
from modules.stylist.model import StylistModel
from modules.stylist.presenter import StylistPresenter
from modules.stylist.view import StylistView
from modules.wardrobe.model import WardrobeModel
from modules.wardrobe.presenter import WardrobePresenter
from modules.wardrobe.view import WardrobeView
from shared.theme import Sizing
from shared.app_icon import apply_window_icon
from shared.widgets.toast import LuxuryToast

SHELL_QSS_PATH = Path(__file__).with_name("main_window.qss")
logger = logging.getLogger(__name__)


class _NavIcon(QWidget):
    """Sidebar navigation line icon."""

    def __init__(self, icon_name: str) -> None:
        super().__init__()
        self._icon_name = icon_name
        self.setObjectName("navIcon")
        self.setFixedSize(20, 20)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        super().paintEvent(event)

        scale = self.width() / 24
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#a7b08a"), max(1.4, 1.6 * scale))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        def point(x: float, y: float) -> QPointF:
            return QPointF(x * scale, y * scale)

        if self._icon_name == "home":
            painter.drawLine(point(12, 20), point(4, 12))
            painter.drawLine(point(12, 20), point(20, 12))
            painter.drawLine(point(4, 12), point(20, 12))
            painter.drawRoundedRect(
                QRectF(8 * scale, 12 * scale, 8 * scale, 9 * scale),
                1,
                1,
            )
            return

        if self._icon_name == "heart":
            path = QPainterPath()
            path.moveTo(point(12, 20))
            path.cubicTo(point(4, 14), point(2, 10), point(5, 7))
            path.cubicTo(point(8, 4), point(11, 6), point(12, 8))
            path.cubicTo(point(13, 6), point(16, 4), point(19, 7))
            path.cubicTo(point(22, 10), point(20, 14), point(12, 20))
            painter.drawPath(path)
            return

        if self._icon_name == "spark":
            painter.drawLine(point(12, 3), point(12, 21))
            painter.drawLine(point(3, 12), point(21, 12))
            painter.drawLine(point(6, 6), point(18, 18))
            painter.drawLine(point(18, 6), point(6, 18))
            return

        if self._icon_name == "calendar":
            painter.drawRoundedRect(
                QRectF(4 * scale, 5 * scale, 16 * scale, 17 * scale),
                2 * scale,
                2 * scale,
            )
            painter.drawLine(point(4, 10), point(20, 10))
            painter.drawLine(point(8, 3), point(8, 7))
            painter.drawLine(point(16, 3), point(16, 7))
            return

        if self._icon_name == "chart":
            painter.drawLine(point(4, 20), point(4, 10))
            painter.drawLine(point(10, 20), point(10, 14))
            painter.drawLine(point(16, 20), point(16, 6))
            painter.drawLine(point(22, 20), point(22, 12))
            painter.drawLine(point(3, 20), point(21, 20))
            return

        if self._icon_name == "shirt":
            path = QPainterPath()
            path.moveTo(point(8, 5))
            path.lineTo(point(5, 7))
            path.lineTo(point(3, 12))
            path.lineTo(point(6, 13))
            path.lineTo(point(7, 10))
            path.lineTo(point(7, 19))
            path.lineTo(point(17, 19))
            path.lineTo(point(17, 10))
            path.lineTo(point(18, 13))
            path.lineTo(point(21, 12))
            path.lineTo(point(19, 7))
            path.lineTo(point(16, 5))
            painter.drawPath(path)
            return


class _SidebarAvatar(QFrame):
    """Sidebar profile avatar with optional photo."""

    def __init__(self) -> None:
        super().__init__()
        self._pixmap: QPixmap | None = None
        self._initial = "A"
        self.setObjectName("sidebarAvatar")
        self.setFixedSize(48, 48)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

    def set_photo(self, pixmap: QPixmap | None, initial: str) -> None:
        self._pixmap = pixmap
        self._initial = (initial[:1].upper() if initial else "A") or "A"
        self.update()

    def paintEvent(self, event) -> None:  # type: ignore[override]
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        inset = 2
        circle = QRectF(
            inset,
            inset,
            self.width() - inset * 2,
            self.height() - inset * 2,
        )
        clip_path = QPainterPath()
        clip_path.addEllipse(circle)
        painter.setClipPath(clip_path)

        if self._pixmap and not self._pixmap.isNull():
            scaled = self._pixmap.scaled(
                int(circle.width()),
                int(circle.height()),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = circle.x() + (circle.width() - scaled.width()) / 2
            y = circle.y() + (circle.height() - scaled.height()) / 2
            painter.drawPixmap(int(x), int(y), scaled)
            return

        font = painter.font()
        font.setPointSize(18)
        font.setFamily("Georgia")
        painter.setFont(font)
        painter.setPen(QColor("#e9c9cf"))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._initial)


class _SidebarProfileControl(QFrame):
    """Sidebar profile footer control."""

    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("sidebarProfileButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)

    def mouseReleaseEvent(self, event) -> None:  # type: ignore[override]
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class MainWindow(QMainWindow):
    """Authenticated desktop shell with reusable navigation infrastructure."""

    def __init__(
        self,
        session: AuthSession,
        navigation: NavigationManager,
        api_client: ApiClient,
        *,
        on_sign_out_requested: Callable[[], None] | None = None,
    ) -> None:
        super().__init__()
        self._session = session
        self._navigation = navigation
        self._api_client = api_client
        self._on_sign_out_requested = on_sign_out_requested
        self._pending_wardrobe_category_id: str | None = None
        self._pending_wardrobe_item_id: str | None = None
        self._pending_outfit_id: str | None = None
        self._pending_open_add_clothing = False
        self._pending_open_create_outfit = False
        self._pending_calendar_event_id: str | None = None
        self._presenters: list[object] = []
        self._presenters_by_route: dict[str, object] = {}
        self._stylist_presenter: StylistPresenter | None = None
        self._nav_buttons: dict[str, QPushButton] = {}
        self._sidebar_profile_button: _SidebarProfileControl | None = None
        self._sidebar_avatar: _SidebarAvatar | None = None
        self._sidebar_name_label: QLabel | None = None
        self._sidebar_email_label: QLabel | None = None

        self.setWindowTitle("Assorté")
        apply_window_icon(self)
        self.setMinimumSize(1200, 800)
        self.resize(Sizing.WINDOW_WIDTH, Sizing.WINDOW_HEIGHT)
        self._load_shell_stylesheet()

        self._content_host = QWidget()
        self._content_host.setObjectName("contentHost")
        self._content_layout = QVBoxLayout(self._content_host)
        self._content_layout.setContentsMargins(28, 22, 32, 32)

        self._navigation.set_content_host(self._content_host)
        self._register_routes()
        self._build_shell()
        self._sync_session_user_from_api()
        self._navigation.navigate("dashboard")
        self._set_active_button("dashboard")
        self._refresh_sidebar_profile()

    def _load_shell_stylesheet(self) -> None:
        self.setStyleSheet(SHELL_QSS_PATH.read_text(encoding="utf-8"))

    def _build_shell(self) -> None:
        root = QWidget()
        root.setObjectName("appShell")
        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        body = QWidget()
        body.setObjectName("appBody")
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)
        body_layout.addWidget(self._build_navigation_panel())
        body_layout.addWidget(self._content_host, stretch=1)

        root_layout.addWidget(body, stretch=1)
        self.setCentralWidget(root)

        self._app_toast = LuxuryToast(self)
        self._app_toast.hide()
        self._position_app_toast()

    def resizeEvent(self, event) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._position_app_toast()

    def _position_app_toast(self) -> None:
        if not hasattr(self, "_app_toast"):
            return
        margin = 28
        self._app_toast.adjustSize()
        x = self.width() - self._app_toast.width() - margin
        y = self.height() - self._app_toast.height() - margin
        self._app_toast.move(max(margin, x), max(margin, y))

    def _build_navigation_panel(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("sidebar")
        panel.setFixedWidth(Sizing.NAV_WIDTH)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(18, 64, 12, 24)
        layout.setSpacing(0)

        brand = QLabel("Assorté")
        brand.setObjectName("sidebarBrand")
        layout.addWidget(brand)
        layout.addSpacing(36)

        nav_host = QWidget()
        nav_host.setObjectName("sidebarNav")
        nav_layout = QVBoxLayout(nav_host)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(6)

        for route_name, label, icon_name in [
            ("dashboard", "Overview", "home"),
            ("analytics", "Insights", "chart"),
            ("wardrobe", "Wardrobe", "shirt"),
            ("outfits", "Outfits", "heart"),
            ("calendar", "Calendar", "calendar"),
            ("stylist", "AI Stylist", "spark"),
        ]:
            nav_layout.addWidget(self._build_nav_button(route_name, label, icon_name))

        layout.addWidget(nav_host)
        layout.addStretch(1)
        layout.addWidget(self._build_sidebar_profile())
        return panel

    def _build_nav_button(
        self,
        route_name: str,
        label: str,
        icon_name: str,
    ) -> QPushButton:
        button = QPushButton()
        button.setObjectName("navButton")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(
            lambda _checked=False, route=route_name: self._navigate(route)
        )

        button_layout = QHBoxLayout(button)
        button_layout.setContentsMargins(0, 0, 12, 0)
        button_layout.setSpacing(14)

        icon = _NavIcon(icon_name)
        text = QLabel(label)
        text.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        button_layout.addWidget(icon)
        button_layout.addWidget(text, stretch=1)

        self._nav_buttons[route_name] = button
        return button

    def _build_sidebar_profile(self) -> QWidget:
        user = self._session.current_user or {}
        display_name = self._sidebar_display_name(user)
        email = str(user.get("email") or "")
        initial = str(display_name)[0].upper() if display_name else "A"

        footer = QWidget()
        footer.setObjectName("sidebarFooter")
        layout = QVBoxLayout(footer)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        divider = QFrame()
        divider.setObjectName("sidebarDivider")
        layout.addWidget(divider)

        profile = _SidebarProfileControl()
        profile.setCursor(Qt.CursorShape.PointingHandCursor)
        profile.clicked.connect(lambda: self._navigate("profile"))
        self._sidebar_profile_button = profile
        profile_layout = QHBoxLayout(profile)
        profile_layout.setContentsMargins(18, 8, 8, 8)
        profile_layout.setSpacing(12)

        avatar = _SidebarAvatar()
        avatar.set_photo(self._load_user_avatar_pixmap(), initial)
        self._sidebar_avatar = avatar

        profile_text = QWidget()
        profile_text.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        text_layout = QVBoxLayout(profile_text)
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)

        name_label = QLabel(display_name)
        name_label.setObjectName("sidebarProfileName")
        name_label.setWordWrap(False)
        name_label.setMinimumWidth(0)
        self._sidebar_name_label = name_label

        email_label = QLabel(email)
        email_label.setObjectName("sidebarProfileEmail")
        email_label.setWordWrap(False)
        email_label.setMinimumWidth(0)
        self._sidebar_email_label = email_label

        link = QLabel("View profile")
        link.setObjectName("sidebarProfileLink")
        link.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        text_layout.addWidget(name_label)
        text_layout.addWidget(email_label)
        text_layout.addWidget(link)

        profile_layout.addWidget(avatar)
        profile_layout.addWidget(profile_text, stretch=1)
        layout.addWidget(profile)

        sign_out_button = QPushButton("Sign out")
        sign_out_button.setObjectName("sidebarSignOutButton")
        sign_out_button.setCursor(Qt.CursorShape.PointingHandCursor)
        sign_out_button.clicked.connect(self._confirm_sign_out)
        layout.addWidget(sign_out_button)
        return footer

    def _confirm_sign_out(self) -> None:
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Sign out")
        dialog.setText("Are you sure you want to sign out?")
        dialog.setIcon(QMessageBox.Icon.Question)
        cancel_button = dialog.addButton(
            "Cancel",
            QMessageBox.ButtonRole.RejectRole,
        )
        sign_out_button = dialog.addButton(
            "Sign Out",
            QMessageBox.ButtonRole.DestructiveRole,
        )
        dialog.setDefaultButton(cancel_button)
        dialog.exec()
        if dialog.clickedButton() is sign_out_button and self._on_sign_out_requested is not None:
            self._on_sign_out_requested()

    @staticmethod
    def _sidebar_display_name(user: dict) -> str:
        display_name = str(user.get("display_name") or "").strip()
        if display_name:
            return display_name
        email = str(user.get("email") or "").strip()
        return email or "Assorté"

    def _sync_session_user_from_api(self) -> None:
        if self._session.access_token is None:
            return
        try:
            user = self._api_client.get(
                "/auth/me",
                access_token=self._session.access_token,
            )
        except Exception:
            return
        self._session.refresh(user)

    def _load_user_avatar_pixmap(self) -> QPixmap | None:
        user = self._session.current_user or {}
        media_url = self._api_client.media_url(user.get("avatar_url"))
        if not media_url:
            return None
        try:
            content = self._api_client.get_bytes(media_url)
        except Exception:
            return None
        pixmap = QPixmap()
        if not pixmap.loadFromData(content):
            return None
        return pixmap

    def _refresh_sidebar_profile(self) -> None:
        if (
            self._sidebar_avatar is None
            or self._sidebar_name_label is None
            or self._sidebar_email_label is None
        ):
            return
        user = self._session.current_user or {}
        display_name = self._sidebar_display_name(user)
        email = str(user.get("email") or "")
        initial = str(display_name)[0].upper() if display_name else "A"
        self._sidebar_avatar.set_photo(self._load_user_avatar_pixmap(), initial)
        self._sidebar_name_label.setText(display_name)
        self._sidebar_email_label.setText(email)

    def _register_routes(self) -> None:
        self._navigation.register("analytics", self._create_analytics)
        self._navigation.register("calendar", self._create_calendar)
        self._navigation.register("dashboard", self._create_dashboard)
        self._navigation.register("wardrobe", self._create_wardrobe)
        self._navigation.register("outfits", self._create_outfits)
        self._navigation.register("profile", self._create_profile)
        self._navigation.register("stylist", self._create_stylist)

    def _track_presenter(self, route_name: str, presenter: object) -> None:
        self._presenters.append(presenter)
        self._presenters_by_route[route_name] = presenter

    def _create_dashboard(self) -> DashboardView:
        user = self._session.current_user or {}
        display_name = user.get("display_name") or user.get("email") or "there"
        view = DashboardView(display_name=str(display_name))
        model = DashboardModel(self._api_client, self._session)
        presenter = DashboardPresenter(view, model)
        view.navigation_requested.connect(self._navigate)
        view.wardrobe_category_requested.connect(self._navigate_to_wardrobe_category)
        view.calendar_requested.connect(lambda: self._navigate("calendar"))
        view.add_clothing_requested.connect(lambda: self._navigate("wardrobe"))
        view.create_outfit_requested.connect(lambda: self._navigate("outfits"))
        view.open_stylist_requested.connect(lambda: self._navigate("stylist"))
        self._track_presenter("dashboard", presenter)
        return view

    def _create_analytics(self) -> AnalyticsView:
        view = AnalyticsView()
        model = AnalyticsModel(self._api_client, self._session)
        presenter = AnalyticsPresenter(view, model)
        self._track_presenter("analytics", presenter)
        return view

    def _create_calendar(self) -> CalendarView:
        view = CalendarView()
        model = CalendarModel(self._api_client, self._session)
        presenter = CalendarPresenter(view, model)
        view.generate_outfit_requested.connect(self._launch_stylist_for_calendar_event)
        view.view_outfit_requested.connect(self._open_outfit_from_calendar)
        self._track_presenter("calendar", presenter)
        return view

    def _create_wardrobe(self) -> WardrobeView:
        view = WardrobeView()
        model = WardrobeModel(self._api_client, self._session)
        presenter = WardrobePresenter(view, model, on_notify=self._show_action_toast)
        pending_category_id = self._pending_wardrobe_category_id
        if pending_category_id:
            view.apply_category_filter(pending_category_id)
            self._pending_wardrobe_category_id = None
        self._track_presenter("wardrobe", presenter)
        return view

    def _create_outfits(self) -> OutfitsView:
        view = OutfitsView()
        model = OutfitsModel(self._api_client, self._session)
        presenter = OutfitsPresenter(view, model, on_notify=self._show_action_toast)
        self._track_presenter("outfits", presenter)
        return view

    def _create_profile(self) -> ProfileView:
        view = ProfileView()
        model = ProfileModel(self._api_client, self._session)
        presenter = ProfilePresenter(
            view,
            model,
            self._session,
            on_user_updated=self._refresh_sidebar_profile,
        )
        self._track_presenter("profile", presenter)
        return view

    def _create_stylist(self) -> StylistView:
        view = StylistView()
        model = StylistModel(self._api_client, self._session)
        presenter = StylistPresenter(view, model)
        presenter.set_route_visibility_checker(
            lambda: self._navigation.current_route == "stylist"
        )
        presenter.set_generation_complete_notifier(self._show_stylist_completion_toast)
        presenter.set_generation_activity_listener(self._sync_stylist_nav_indicator)
        presenter.set_outfit_saved_listener(self._handle_stylist_outfit_saved_for_calendar)
        self._stylist_presenter = presenter
        self._track_presenter("stylist", presenter)
        return view

    def _show_action_toast(self, message: str) -> None:
        self._app_toast.show_message(message)
        self._position_app_toast()

    def _show_stylist_completion_toast(self, message: str) -> None:
        self._app_toast.show_message(
            message,
            duration_ms=4500,
            on_click=lambda: self._navigate("stylist"),
        )
        self._position_app_toast()

    def _sync_stylist_nav_indicator(self, active: bool) -> None:
        button = self._nav_buttons.get("stylist")
        if button is None:
            return
        button.setProperty("thinking", active)
        button.style().unpolish(button)
        button.style().polish(button)
        button.update()

    def _launch_stylist_for_calendar_event(self, event: dict) -> None:
        event_id = str(event.get("id") or "")
        if event_id:
            self._pending_calendar_event_id = event_id
        self._navigate("stylist")
        presenter = self._presenters_by_route.get("stylist")
        if presenter is not None and hasattr(presenter, "launch_for_calendar_event"):
            presenter.launch_for_calendar_event(event)

    def _open_outfit_from_calendar(self, outfit_id: str) -> None:
        self._navigate("outfits")
        presenter = self._presenters_by_route.get("outfits")
        if presenter is not None and hasattr(presenter, "open_outfit_by_id"):
            presenter.open_outfit_by_id(outfit_id)

    def _handle_stylist_outfit_saved_for_calendar(self, outfit: dict) -> None:
        event_id = self._pending_calendar_event_id
        outfit_id = str(outfit.get("id") or "")
        if not event_id or not outfit_id:
            return
        calendar_presenter = self._presenters_by_route.get("calendar")
        if calendar_presenter is not None and hasattr(calendar_presenter, "link_outfit_to_event"):
            calendar_presenter.link_outfit_to_event(event_id, outfit_id)
        self._pending_calendar_event_id = None

    def _navigate_to_wardrobe_category(self, category_id: str) -> None:
        self._pending_wardrobe_category_id = category_id or None
        self._navigate("wardrobe")

    def _navigate(self, route_name: str) -> None:
        if not self._navigation.has_route(route_name):
            logger.warning("Navigation blocked: unknown route %r", route_name)
            self._show_action_toast("That screen is not available yet.")
            return

        if route_name == "wardrobe" and self._pending_wardrobe_category_id:
            cached_view = self._navigation.get_cached_view("wardrobe")
            if cached_view is not None and hasattr(cached_view, "apply_category_filter"):
                cached_view.apply_category_filter(self._pending_wardrobe_category_id)
                self._pending_wardrobe_category_id = None

        try:
            self._navigation.navigate(route_name)
        except Exception:
            logger.exception("Navigation failed for route %r", route_name)
            self._show_action_toast(
                "We couldn't open that screen just now. Please try again in a moment."
            )
            return

        self._set_active_button(route_name)
        self._refresh_sidebar_profile()

        presenter = self._presenters_by_route.get(route_name)
        if presenter is not None and hasattr(presenter, "load"):
            try:
                presenter.load()
            except Exception:
                logger.exception("Presenter load failed for route %r", route_name)
                self._show_action_toast(
                    "We couldn't refresh that screen just now. Please try again in a moment."
                )

    def _set_active_button(self, route_name: str) -> None:
        for button_route, button in self._nav_buttons.items():
            is_active = button_route == route_name
            button.setProperty("active", is_active)
            button.style().unpolish(button)
            button.style().polish(button)
            button.update()
