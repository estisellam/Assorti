"""Quiet Luxury QtCharts widgets for the dedicated analytics screen."""

from __future__ import annotations

import re

from modules.analytics.analytics import (
    ChartSlice,
    InsightCard,
    WardrobeAnalyticsSnapshot,
)
from PySide6.QtCharts import (
    QBarCategoryAxis,
    QBarSeries,
    QBarSet,
    QCategoryAxis,
    QChart,
    QChartView,
    QHorizontalStackedBarSeries,
    QLineSeries,
    QPieSeries,
    QValueAxis,
)
from PySide6.QtCore import QMargins, QPointF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QResizeEvent
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from shared.widgets.line_icon import LineIcon

CHART_ACCENT = QColor("#C9B6A6")
CHART_TEXT = QColor("#F5F3F1")
CHART_MUTED = QColor("#B0AAA4")
CHART_GRID = QColor(60, 60, 62)
CHART_BORDER = QColor(255, 255, 255, 44)
EMPTY_BAR = QColor("#2A2A2C")
RESPONSIVE_CHART_BREAKPOINT = 820
ROW_HEIGHT = 36
CHART_MIN_HEIGHT = 180
INSIGHT_ICONS = ("spark", "gem", "palette", "shirt")

CATEGORY_COLORS = (
    QColor("#C9B6A6"),
    QColor("#B8A398"),
    QColor("#A7B08A"),
    QColor("#D8B4A0"),
    QColor("#8FB7C6"),
    QColor("#E6C27A"),
)

COLOR_ALIASES: dict[str, str] = {
    "beige": "#D8C3A5",
    "black": "#111113",
    "blue": "#4B78A8",
    "brown": "#795548",
    "burgundy": "#6D2638",
    "camel": "#C19A6B",
    "cream": "#FFF3D6",
    "gold": "#C9A74D",
    "gray": "#8A8A8D",
    "green": "#527A58",
    "grey": "#8A8A8D",
    "ivory": "#FFFFF0",
    "khaki": "#A89F72",
    "navy": "#1D2F4F",
    "olive": "#66704A",
    "orange": "#D77A38",
    "pink": "#D88FA6",
    "purple": "#77558A",
    "red": "#A94242",
    "silver": "#B9BDC2",
    "tan": "#C49A6C",
    "teal": "#397C7A",
    "white": "#F4F2ED",
    "yellow": "#D8B94C",
}


def _resolve_clothing_color(label: str) -> QColor:
    """Resolve a detected color label to its real display color."""
    normalized = label.strip().lower()
    for candidate in re.split(r"[/,&+-]", normalized):
        color_name = candidate.strip()
        if color_name in COLOR_ALIASES:
            return QColor(COLOR_ALIASES[color_name])
        qt_color = QColor(color_name)
        if qt_color.isValid():
            return qt_color
    return QColor("#8C837C")


def _axis_label(label: str, value: int) -> str:
    """Build a clear axis label with an explicit item count."""
    unit = "item" if value == 1 else "items"
    return f"{label}  ·  {value} {unit}"


def _build_horizontal_count_chart(
    slices: tuple[ChartSlice, ...],
    *,
    use_clothing_colors: bool,
) -> QChart:
    """Build a QtCharts horizontal bar chart with labels and item counts."""
    chart = QChart()
    visible = tuple(row for row in slices if row.value > 0)
    if not visible:
        empty = QBarSet("Empty")
        empty.append(0.0)
        empty.setColor(EMPTY_BAR)
        series = QHorizontalStackedBarSeries()
        series.append(empty)
        chart.addSeries(series)
        axis_y = QBarCategoryAxis()
        axis_y.append(["—"])
        axis_y.setLabelsBrush(CHART_MUTED)
        chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
        series.attachAxis(axis_y)
        _style_chart(chart)
        return chart

    # One QBarSet per row so each bar can use its own Quiet Luxury / clothing color.
    series = QHorizontalStackedBarSeries()
    series.setLabelsVisible(True)
    series.setLabelsFormat("@value")
    series.setLabelsPosition(
        QHorizontalStackedBarSeries.LabelsPosition.LabelsOutsideEnd
    )
    series.setBarWidth(0.62)

    labels: list[str] = []
    count = len(visible)
    for index, slice_data in enumerate(visible):
        labels.append(_axis_label(slice_data.label, slice_data.value))
        bar_set = QBarSet(slice_data.label)
        for position in range(count):
            bar_set.append(
                float(slice_data.value) if position == index else 0.0
            )
        if use_clothing_colors:
            color = _resolve_clothing_color(slice_data.label)
        else:
            color = CATEGORY_COLORS[index % len(CATEGORY_COLORS)]
        bar_set.setColor(color)
        bar_set.setBorderColor(CHART_BORDER)
        bar_set.setLabelColor(CHART_TEXT)
        series.append(bar_set)

    chart.addSeries(series)

    axis_y = QBarCategoryAxis()
    axis_y.append(labels)
    axis_y.setLabelsBrush(CHART_TEXT)
    axis_y.setGridLineVisible(False)
    chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
    series.attachAxis(axis_y)

    axis_x = QValueAxis()
    axis_x.setLabelsBrush(CHART_MUTED)
    axis_x.setGridLineColor(CHART_GRID)
    axis_x.setMinorGridLineVisible(False)
    axis_x.setLabelFormat("%d")
    maximum = max(slice_data.value for slice_data in visible)
    axis_x.setRange(0, max(1, int(maximum * 1.18)))
    chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
    series.attachAxis(axis_x)

    _style_chart(chart)
    return chart


def _build_pie_chart(slices: tuple[ChartSlice, ...]) -> QChart:
    """Build an embedded category-distribution pie chart."""
    chart = QChart()
    series = QPieSeries()
    series.setHoleSize(0.42)
    visible = tuple(row for row in slices if row.value > 0)
    for index, slice_data in enumerate(visible):
        pie_slice = series.append(slice_data.label, float(slice_data.value))
        pie_slice.setColor(CATEGORY_COLORS[index % len(CATEGORY_COLORS)])
        pie_slice.setBorderColor(CHART_BORDER)
        pie_slice.setLabel(
            f"{slice_data.label} · {slice_data.value}"
        )
        pie_slice.setLabelColor(CHART_TEXT)
        pie_slice.setLabelVisible(True)
    chart.addSeries(series)
    _style_chart(chart)
    return chart


def _build_bar_chart(slices: tuple[ChartSlice, ...]) -> QChart:
    """Build an embedded vertical bar chart."""
    chart = QChart()
    visible = tuple(row for row in slices if row.value > 0)
    values = QBarSet("Pieces")
    values.setColor(CHART_ACCENT)
    values.setBorderColor(CHART_BORDER)
    values.setLabelColor(CHART_TEXT)
    values.append([float(row.value) for row in visible])

    series = QBarSeries()
    series.append(values)
    series.setLabelsVisible(True)
    series.setLabelsFormat("@value")
    chart.addSeries(series)

    axis_x = QBarCategoryAxis()
    axis_x.append([row.label for row in visible])
    axis_x.setLabelsBrush(CHART_TEXT)
    chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
    series.attachAxis(axis_x)

    axis_y = QValueAxis()
    axis_y.setRange(0, max(1, max(row.value for row in visible)))
    axis_y.setLabelFormat("%d")
    axis_y.setLabelsBrush(CHART_MUTED)
    axis_y.setGridLineColor(CHART_GRID)
    chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
    series.attachAxis(axis_y)
    _style_chart(chart)
    return chart


def _build_line_chart(slices: tuple[ChartSlice, ...]) -> QChart:
    """Build an embedded wardrobe-growth line chart."""
    chart = QChart()
    visible = tuple(row for row in slices if row.value > 0)
    series = QLineSeries()
    series.setName("Pieces added")
    series.setColor(CHART_ACCENT)
    series.setPointsVisible(True)
    for index, slice_data in enumerate(visible):
        series.append(QPointF(float(index), float(slice_data.value)))
    chart.addSeries(series)

    axis_x = QCategoryAxis()
    axis_x.setStartValue(0)
    for index, slice_data in enumerate(visible):
        axis_x.append(slice_data.label, float(index))
    axis_x.setLabelsPosition(QCategoryAxis.AxisLabelsPosition.AxisLabelsPositionOnValue)
    axis_x.setLabelsBrush(CHART_TEXT)
    axis_x.setGridLineVisible(False)
    chart.addAxis(axis_x, Qt.AlignmentFlag.AlignBottom)
    series.attachAxis(axis_x)

    axis_y = QValueAxis()
    axis_y.setRange(0, max(1, max(row.value for row in visible)))
    axis_y.setLabelFormat("%d")
    axis_y.setLabelsBrush(CHART_MUTED)
    axis_y.setGridLineColor(CHART_GRID)
    chart.addAxis(axis_y, Qt.AlignmentFlag.AlignLeft)
    series.attachAxis(axis_y)
    _style_chart(chart)
    return chart


def _style_chart(chart: QChart) -> None:
    """Apply Quiet Luxury chart chrome without a business-dashboard look."""
    chart.setBackgroundVisible(False)
    chart.setPlotAreaBackgroundVisible(False)
    chart.legend().setVisible(False)
    chart.setAnimationOptions(QChart.AnimationOption.NoAnimation)
    chart.setMargins(QMargins(0, 4, 8, 0))
    title_font = QFont()
    title_font.setPointSize(10)
    chart.setTitleFont(title_font)
    chart.setTitleBrush(CHART_TEXT)


def _chart_view(chart: QChart, *, rows: int) -> QChartView:
    """Wrap a QChart in a QChartView sized for the number of rows."""
    view = QChartView(chart)
    view.setObjectName("analyticsChartView")
    view.setRenderHint(QPainter.RenderHint.Antialiasing)
    view.setMinimumHeight(max(CHART_MIN_HEIGHT, rows * ROW_HEIGHT + 48))
    view.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.MinimumExpanding,
    )
    return view


def _empty_message(*, use_clothing_colors: bool) -> QLabel:
    empty = QLabel(
        "Add clothing items to reveal your color palette."
        if use_clothing_colors
        else "Add clothing items to reveal your category mix."
    )
    empty.setObjectName("analyticsEmptyMessage")
    empty.setWordWrap(True)
    return empty


class _AnalyticsChartCard(QFrame):
    """Single titled chart card with an accent icon."""

    def __init__(self, title: str, *, icon_name: str, subtitle: str = "") -> None:
        super().__init__()
        self.setObjectName("analyticsChartCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(10)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        icon_wrap = QFrame()
        icon_wrap.setObjectName("analyticsChartIcon")
        icon_wrap.setFixedSize(32, 32)
        icon_layout = QHBoxLayout(icon_wrap)
        icon_layout.setContentsMargins(0, 0, 0, 0)
        icon_layout.addWidget(
            LineIcon(icon_name, size=16, color="#a7b08a"),
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        header.addWidget(icon_wrap)

        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(2)
        heading = QLabel(title)
        heading.setObjectName("analyticsChartTitle")
        titles.addWidget(heading)
        if subtitle:
            caption = QLabel(subtitle)
            caption.setObjectName("analyticsChartSubtitle")
            caption.setWordWrap(True)
            titles.addWidget(caption)
        header.addLayout(titles, stretch=1)
        layout.addLayout(header)

        self._body = QVBoxLayout()
        self._body.setContentsMargins(0, 0, 0, 0)
        self._body.setSpacing(8)
        layout.addLayout(self._body)

    def set_content(self, widget: QWidget) -> None:
        _clear_layout(self._body)
        widget.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.MinimumExpanding,
        )
        self._body.addWidget(widget)


class _InsightCardsPanel(QFrame):
    """Intelligent insight cards from wardrobe intelligence."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("analyticsInsightPanel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self._grid = QGridLayout()
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setHorizontalSpacing(12)
        self._grid.setVerticalSpacing(12)
        layout.addLayout(self._grid)

    def set_cards(self, cards: tuple[InsightCard, ...]) -> None:
        _clear_layout(self._grid)
        if not cards:
            return
        for index, card in enumerate(cards):
            frame = QFrame()
            frame.setObjectName("analyticsInsightCard")
            card_layout = QHBoxLayout(frame)
            card_layout.setContentsMargins(16, 16, 16, 16)
            card_layout.setSpacing(12)

            icon_wrap = QFrame()
            icon_wrap.setObjectName("analyticsInsightIcon")
            icon_wrap.setFixedSize(34, 34)
            icon_layout = QHBoxLayout(icon_wrap)
            icon_layout.setContentsMargins(0, 0, 0, 0)
            icon_layout.addWidget(
                LineIcon(
                    INSIGHT_ICONS[index % len(INSIGHT_ICONS)],
                    size=16,
                    color="#e9c9cf",
                ),
                alignment=Qt.AlignmentFlag.AlignCenter,
            )
            card_layout.addWidget(icon_wrap, alignment=Qt.AlignmentFlag.AlignTop)

            text = QVBoxLayout()
            text.setContentsMargins(0, 0, 0, 0)
            text.setSpacing(4)
            title = QLabel(card.title)
            title.setObjectName("analyticsInsightTitle")
            title.setWordWrap(True)
            body = QLabel(card.observation)
            body.setObjectName("analyticsInsightBody")
            body.setWordWrap(True)
            text.addWidget(title)
            text.addWidget(body)
            card_layout.addLayout(text, stretch=1)

            row, column = divmod(index, 2)
            self._grid.addWidget(frame, row, column)


class WardrobeAnalyticsPanel(QFrame):
    """Embedded Statistics surface with pie, bar, and line charts."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("wardrobeAnalyticsPanel")
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._outer.setSpacing(22)

        self._empty_state = QLabel(
            "Add your first pieces to begin seeing your wardrobe by category and color."
        )
        self._empty_state.setObjectName("analyticsEmptyMessage")
        self._empty_state.setWordWrap(True)
        self._empty_state.hide()
        self._outer.addWidget(self._empty_state)

        self._summary = QLabel("Your wardrobe at a glance")
        self._summary.setObjectName("analyticsSummary")
        self._outer.addWidget(self._summary)

        self._charts = QFrame()
        self._charts.setObjectName("analyticsChartGrid")
        self._charts_layout = QGridLayout(self._charts)
        self._charts_layout.setContentsMargins(0, 0, 0, 0)
        self._charts_layout.setHorizontalSpacing(16)
        self._charts_layout.setVerticalSpacing(16)
        self._charts_layout.setColumnStretch(0, 1)
        self._charts_layout.setColumnStretch(1, 1)

        self._distribution_card = _AnalyticsChartCard(
            "Clothing Categories",
            icon_name="shirt",
            subtitle="Share of pieces in each category",
        )
        self._colors_card = _AnalyticsChartCard(
            "Color Distribution",
            icon_name="palette",
            subtitle="Your most-worn colors, shown as they appear in your wardrobe",
        )
        self._seasons_card = _AnalyticsChartCard(
            "Seasonal Balance",
            icon_name="spark",
            subtitle="Pieces available for each season",
        )
        self._growth_card = _AnalyticsChartCard(
            "Wardrobe Growth",
            icon_name="chart",
            subtitle="Pieces added over time",
        )
        self._charts_stacked: bool | None = None
        self._apply_chart_layout(stacked=False)
        self._outer.addWidget(self._charts)

        self._insights_heading = QLabel("What Adèle notices")
        self._insights_heading.setObjectName("analyticsSectionTitle")
        self._insight_panel = _InsightCardsPanel()
        self._insights_heading.hide()
        self._insight_panel.hide()
        self._outer.addWidget(self._insights_heading)
        self._outer.addWidget(self._insight_panel)

    def set_snapshot(self, snapshot: WardrobeAnalyticsSnapshot) -> None:
        """Render the focused analytics surface from a precomputed snapshot."""
        is_empty = snapshot.is_empty and not any(
            slice_.value > 0
            for group in (
                snapshot.wardrobe_distribution,
                snapshot.color_distribution,
            )
            for slice_ in group
        )
        self._empty_state.setVisible(is_empty)

        total_items = sum(slice_.value for slice_ in snapshot.wardrobe_distribution)
        if total_items == 0:
            total_items = sum(slice_.value for slice_ in snapshot.favorite_distribution)
        represented_categories = sum(
            1 for slice_ in snapshot.wardrobe_distribution if slice_.value > 0
        )
        self._summary.setText(
            f"{total_items} {'piece' if total_items == 1 else 'pieces'}"
            f" · {represented_categories} "
            f"{'category' if represented_categories == 1 else 'categories'} represented"
        )

        self._distribution_card.set_content(
            self._chart_or_empty(
                snapshot.wardrobe_distribution,
                use_clothing_colors=False,
                chart_kind="pie",
            )
        )
        self._colors_card.set_content(
            self._chart_or_empty(
                snapshot.color_distribution,
                use_clothing_colors=True,
                chart_kind="horizontal_bar",
            )
        )
        self._seasons_card.set_content(
            self._chart_or_empty(
                snapshot.season_distribution,
                use_clothing_colors=False,
                chart_kind="bar",
            )
        )
        self._growth_card.set_content(
            self._chart_or_empty(
                snapshot.wardrobe_growth,
                use_clothing_colors=False,
                chart_kind="line",
            )
        )

        has_insights = bool(snapshot.insight_cards)
        self._insight_panel.set_cards(snapshot.insight_cards)
        self._insights_heading.setVisible(has_insights)
        self._insight_panel.setVisible(has_insights)

    @staticmethod
    def _chart_or_empty(
        slices: tuple[ChartSlice, ...],
        *,
        use_clothing_colors: bool,
        chart_kind: str,
    ) -> QWidget:
        visible = tuple(row for row in slices if row.value > 0)
        if not visible:
            return _empty_message(use_clothing_colors=use_clothing_colors)
        if chart_kind == "pie":
            chart = _build_pie_chart(visible)
        elif chart_kind == "bar":
            chart = _build_bar_chart(visible)
        elif chart_kind == "line":
            chart = _build_line_chart(visible)
        else:
            chart = _build_horizontal_count_chart(
                visible,
                use_clothing_colors=use_clothing_colors,
            )
        return _chart_view(chart, rows=len(visible))

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Stack charts on narrow windows and pair them on wider screens."""
        super().resizeEvent(event)
        self._apply_chart_layout(
            stacked=event.size().width() < RESPONSIVE_CHART_BREAKPOINT
        )

    def _apply_chart_layout(self, *, stacked: bool) -> None:
        if self._charts_stacked == stacked:
            return
        self._charts_stacked = stacked
        if stacked:
            self._charts_layout.setColumnStretch(0, 1)
            self._charts_layout.setColumnStretch(1, 0)
            self._charts_layout.addWidget(self._distribution_card, 0, 0)
            self._charts_layout.addWidget(self._colors_card, 1, 0)
            self._charts_layout.addWidget(self._seasons_card, 2, 0)
            self._charts_layout.addWidget(self._growth_card, 3, 0)
        else:
            self._charts_layout.setColumnStretch(0, 1)
            self._charts_layout.setColumnStretch(1, 1)
            self._charts_layout.addWidget(self._distribution_card, 0, 0)
            self._charts_layout.addWidget(self._colors_card, 0, 1)
            self._charts_layout.addWidget(self._seasons_card, 1, 0)
            self._charts_layout.addWidget(self._growth_card, 1, 1)


def _clear_layout(layout: QVBoxLayout | QGridLayout) -> None:
    """Delete widgets owned by a dynamic layout."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.deleteLater()
