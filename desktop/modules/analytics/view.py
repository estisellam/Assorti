"""Dedicated wardrobe analytics screen."""

from __future__ import annotations

from pathlib import Path

from modules.analytics.analytics import WardrobeAnalyticsSnapshot
from modules.analytics.chart_widgets import WardrobeAnalyticsPanel
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget
from shared.base import BaseView
from shared.widgets import ErrorBanner
from shared.widgets.page_header import PageHeader

ANALYTICS_QSS_PATH = Path(__file__).with_name("analytics.qss")


class AnalyticsView(BaseView):
    """Quiet Luxury wardrobe insights screen."""

    route_name = "analytics"
    page_title = "Wardrobe Insights"

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("analyticsView")
        if ANALYTICS_QSS_PATH.exists():
            self.setStyleSheet(ANALYTICS_QSS_PATH.read_text(encoding="utf-8"))
        self._analytics_panel: WardrobeAnalyticsPanel | None = None
        self._loading_overlay: QFrame | None = None
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(32, 24, 32, 32)
        root.setSpacing(16)

        header = PageHeader(
            "Wardrobe Insights",
            "See what you own by category and color.",
        )
        root.addWidget(header)

        self._error_banner = ErrorBanner()
        self._error_banner.hide()
        root.addWidget(self._error_banner)

        self._loading_overlay = QFrame(self)
        self._loading_overlay.setObjectName("analyticsLoadingOverlay")
        loading_layout = QVBoxLayout(self._loading_overlay)
        loading_layout.setContentsMargins(16, 12, 16, 12)
        loading_layout.addWidget(QLabel("Loading wardrobe statistics…"))
        self._loading_overlay.hide()
        root.addWidget(self._loading_overlay)

        scroll = QScrollArea()
        scroll.setObjectName("analyticsPageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(scroll, stretch=1)

        host = QWidget()
        host.setObjectName("analyticsPageContent")
        host_layout = QVBoxLayout(host)
        host_layout.setContentsMargins(0, 0, 0, 0)
        host_layout.setSpacing(0)

        self._analytics_panel = WardrobeAnalyticsPanel()
        host_layout.addWidget(self._analytics_panel)
        host_layout.addStretch(1)
        scroll.setWidget(host)

    def set_loading(self, is_loading: bool) -> None:
        if self._loading_overlay is not None:
            self._loading_overlay.setVisible(is_loading)

    def clear_error(self) -> None:
        self._error_banner.clear_message()

    def show_error(self, message: str) -> None:
        self._error_banner.show_message(message)
        self.set_loading(False)

    def set_analytics_snapshot(self, snapshot: WardrobeAnalyticsSnapshot) -> None:
        """Render wardrobe analytics charts from a precomputed snapshot."""
        if self._analytics_panel is not None:
            self._analytics_panel.set_snapshot(snapshot)
