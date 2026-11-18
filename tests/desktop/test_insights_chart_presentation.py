"""Presentation-level tests for the wardrobe Insights charts."""

from __future__ import annotations

import inspect

from PySide6.QtCharts import (
    QBarSeries,
    QChartView,
    QHorizontalStackedBarSeries,
    QLineSeries,
    QPieSeries,
)

from modules.analytics import chart_widgets
from modules.analytics.analytics import ChartSlice, WardrobeAnalyticsSnapshot
from modules.analytics.chart_widgets import _resolve_clothing_color
from modules.analytics.view import AnalyticsView


def test_required_clothing_colors_use_true_color_swatches() -> None:
    expected = {
        "Black": "#111113",
        "White": "#f4f2ed",
        "Beige": "#d8c3a5",
        "Navy": "#1d2f4f",
        "Blue": "#4b78a8",
        "Green": "#527a58",
        "Red": "#a94242",
    }

    assert {
        label: _resolve_clothing_color(label).name().lower() for label in expected
    } == expected


def test_compound_color_uses_its_first_detected_clothing_color() -> None:
    assert _resolve_clothing_color("Navy / White").name().lower() == "#1d2f4f"


def test_insights_charts_are_implemented_with_qtcharts() -> None:
    """Course requirement: Insights charts must use QtCharts components."""
    source = inspect.getsource(chart_widgets)
    assert "from PySide6.QtCharts import" in source
    assert "QChart" in source
    assert "QChartView" in source
    assert "QHorizontalStackedBarSeries" in source or "QHorizontalBarSeries" in source
    assert "QBarSet" in source
    assert "QBarCategoryAxis" in source
    assert "_build_horizontal_count_chart" in source
    assert "class _ValueBar" not in source
    assert hasattr(chart_widgets, "_build_horizontal_count_chart")
    assert hasattr(chart_widgets, "_chart_view")


def test_statistics_loading_widget_is_embedded(qapp) -> None:
    """Loading Statistics must not display a parentless Qt window."""
    view = AnalyticsView()
    view.show()
    view.set_loading(True)
    qapp.processEvents()

    loading = view._loading_overlay
    assert loading is not None
    assert loading.parentWidget() is view
    assert loading not in qapp.topLevelWidgets()

    view.close()
    view.deleteLater()


def test_statistics_embeds_pie_bar_and_line_charts(qapp) -> None:
    """All required chart types render as children of the Statistics page."""
    view = AnalyticsView()
    view.resize(1000, 900)
    view.show()
    snapshot = WardrobeAnalyticsSnapshot(
        is_empty=False,
        wardrobe_distribution=(
            ChartSlice("Tops", 3),
            ChartSlice("Shoes", 2),
        ),
        season_distribution=(
            ChartSlice("Spring", 2),
            ChartSlice("Winter", 3),
        ),
        color_distribution=(
            ChartSlice("Black", 3),
            ChartSlice("White", 2),
        ),
        wardrobe_growth=(
            ChartSlice("Jan 2026", 1),
            ChartSlice("Feb 2026", 2),
        ),
    )

    view.set_analytics_snapshot(snapshot)
    qapp.processEvents()

    chart_views = view.findChildren(QChartView)
    series = [
        chart_series
        for chart_view in chart_views
        for chart_series in chart_view.chart().series()
    ]
    assert len(chart_views) == 4
    assert all(chart_view.parentWidget() is not None for chart_view in chart_views)
    assert all(chart_view not in qapp.topLevelWidgets() for chart_view in chart_views)
    assert any(isinstance(chart_series, QPieSeries) for chart_series in series)
    assert any(
        isinstance(chart_series, (QBarSeries, QHorizontalStackedBarSeries))
        for chart_series in series
    )
    assert any(isinstance(chart_series, QLineSeries) for chart_series in series)

    view.close()
    view.deleteLater()
