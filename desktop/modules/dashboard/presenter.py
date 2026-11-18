"""Dashboard desktop presenter."""

from __future__ import annotations

import logging
from typing import Any

from core.api_client import ApiClientError
from core.api_errors import should_surface_api_error
from PySide6.QtCore import QObject, QThread, Qt, Signal, Slot
from shiboken6 import isValid

from modules.dashboard.daily_inspiration import daily_inspiration_for
from modules.dashboard.model import DashboardModel, DashboardStats
from modules.dashboard.view import DashboardView
from shared.base import BasePresenter

logger = logging.getLogger(__name__)


class _DashboardWorker(QObject):
    """Background worker for a single dashboard section."""

    finished = Signal(object)
    failed = Signal(str)

    def __init__(self, operation) -> None:
        super().__init__()
        self._operation = operation

    def run(self) -> None:
        try:
            result = self._operation()
        except (ApiClientError, RuntimeError) as exc:
            if should_surface_api_error(exc):
                self.failed.emit(str(exc))
        else:
            self.finished.emit(result)


class _DashboardTaskFinisher(QObject):
    """Deliver dashboard worker results on the GUI thread."""

    def __init__(
        self,
        *,
        presenter: DashboardPresenter,
        worker: _DashboardWorker,
        thread: QThread,
        on_success,
        task_name: str,
        parent: QObject,
    ) -> None:
        super().__init__(parent)
        self._presenter = presenter
        self._worker = worker
        self._thread = thread
        self._on_success = on_success
        self._task_name = task_name

    @Slot(object)
    def handle_success(self, payload: object) -> None:
        if not self._presenter._view_is_alive():
            return
        logger.info("Dashboard task completed: %s", self._task_name)
        self._on_success(payload)

    @Slot(str)
    def handle_failure(self, message: str) -> None:
        if not self._presenter._view_is_alive():
            return
        logger.warning("Dashboard task failed: %s (%s)", self._task_name, message)

    @Slot()
    def quit_thread(self) -> None:
        if self._thread.isRunning():
            self._thread.quit()

    @Slot()
    def release_task(self) -> None:
        self._presenter._release_worker(self._worker, self._thread)


class DashboardPresenter(BasePresenter[DashboardView, DashboardModel]):
    """Coordinate dashboard interactions and filtered data rendering."""

    def __init__(self, view: DashboardView, model: DashboardModel) -> None:
        super().__init__(view, model)
        self._categories: list[dict[str, Any]] = []
        self._clothing_items: list[dict[str, Any]] = []
        self._outfits: list[dict[str, Any]] = []
        self._category_summaries: list[dict[str, Any]] = []
        self._stats = DashboardStats(0, 0, 0, 0, None, None)
        self._load_generation = 0
        self._workers: list[_DashboardWorker] = []
        self._threads: list[QThread] = []

        self.view.search_changed.connect(self._render_filtered)
        self.view.filters_changed.connect(self._render_filtered)
        self.view.clear_filters_requested.connect(self._clear_filters)
        self.load()

    def load(self) -> None:
        """Load dashboard sections asynchronously."""
        self._load_generation += 1
        generation = self._load_generation
        self.view.clear_error()
        self.view.set_loading(False)
        self.view.set_hero_content(
            greeting=self.view.hero_greeting(),
            headline="Ready to style today?",
            subtitle="Gathering your wardrobe snapshot…",
            stats=(),
        )
        self.view.set_daily_inspiration(
            daily_inspiration_for(user_seed=self.model.user_seed)
        )

        self._run_section(
            task_name="categories",
            operation=self.model.load_categories,
            on_success=lambda payload, gen=generation: self._apply_categories(payload, gen),
        )
        self._run_section(
            task_name="clothing_items",
            operation=self.model.load_clothing_items,
            on_success=lambda payload, gen=generation: self._apply_clothing_items(payload, gen),
        )
        self._run_section(
            task_name="outfits",
            operation=self.model.load_outfits,
            on_success=lambda payload, gen=generation: self._apply_outfits(payload, gen),
        )
        self._run_section(
            task_name="calendar_events",
            operation=self.model.load_calendar_events,
            on_success=lambda payload, gen=generation: self._apply_events(payload, gen),
        )

    def _clear_filters(self) -> None:
        self.view.reset_filters()
        self._render_filtered()

    def _apply_categories(self, categories: list[dict[str, Any]], generation: int) -> None:
        if generation != self._load_generation:
            return
        self._categories = categories
        self._category_summaries = self.model.build_category_summaries(
            self._categories,
            self._clothing_items,
        )
        self._update_category_cards()
        self._refresh_derived_sections(generation)

    def _apply_clothing_items(self, clothing_items: list[dict[str, Any]], generation: int) -> None:
        if generation != self._load_generation:
            return
        self._clothing_items = clothing_items
        self._refresh_derived_sections(generation)

    def _apply_outfits(self, outfits: list[dict[str, Any]], generation: int) -> None:
        if generation != self._load_generation:
            return
        self._outfits = outfits
        self._refresh_derived_sections(generation)

    def _update_category_cards(self) -> None:
        """Push the current category summaries to the dashboard strip."""
        self.view.set_categories(
            self._category_cards(self._clothing_items, "", {})
        )

    def _refresh_derived_sections(self, generation: int) -> None:
        if generation != self._load_generation:
            return

        self._category_summaries = self.model.build_category_summaries(
            self._categories,
            self._clothing_items,
        )
        self._stats = self.model.build_stats(
            self._categories,
            self._clothing_items,
            self._outfits,
        )
        self.view.set_hero_content(
            greeting=self.view.hero_greeting(),
            headline="Ready to style today?",
            subtitle="",
            stats=(),
        )
        self._render_filtered()

        inspiration = self.model.pick_inspiration_outfit(self._outfits)
        self.view.set_inspiration_outfit(
            inspiration,
            media_url_resolver=self.model.resolve_media_url,
            media_loader=self.model.load_media,
        )

    def _apply_events(self, events: list[dict[str, Any]], generation: int) -> None:
        if generation != self._load_generation:
            return
        self.view.set_upcoming_events(events)

    def _hero_subtitle(self) -> str:
        if self._stats.recently_added_name:
            return f"Your latest addition: {self._stats.recently_added_name}."
        if self._stats.items == 0:
            return "Start with one piece — Adèle will help you build from there."
        return "Everything you own, styled with intention."

    def _hero_stats(self) -> tuple[str, ...]:
        stats: list[str] = [
            f"{self._stats.items} wardrobe items",
            f"{self._stats.outfits} saved outfits",
        ]
        if self._stats.favorite_category:
            stats.append(f"Most worn category: {self._stats.favorite_category}")
        if self._stats.favorites:
            stats.append(f"{self._stats.favorites} favorites")
        return tuple(stats[:4])

    def _render_filtered(self) -> None:
        search = self.view.search_text().strip().lower()
        filters = self.view.current_filters()
        clothing_items = self._filtered_items(search, filters)
        outfits = self._filtered_outfits(search, filters)

        self.view.set_compact_stats(
            items=self._stats.items,
            outfits=self._stats.outfits,
            favorites=self._stats.favorites,
            categories=self._stats.categories,
        )
        self.view.set_recent_items(
            self.model.sort_recent_items(clothing_items)[:5],
            media_url_resolver=self.model.resolve_media_url,
            media_loader=self.model.load_media,
        )
        self.view.set_categories(self._category_cards(clothing_items, search, filters))
        self.view.set_filter_state_active(self._has_active_filters(search, filters))
        self.view.set_empty_filter_message_visible(
            self._has_active_filters(search, filters)
            and not clothing_items
            and not outfits
        )

    def _category_cards(
        self,
        clothing_items: list[dict[str, Any]],
        search: str,
        filters: dict[str, Any],
    ) -> list[dict[str, Any]]:
        _ = (clothing_items, search, filters)
        cards: list[dict[str, Any]] = []
        for summary in self._category_summaries:
            category = summary["category"]
            cards.append(
                {
                    "id": str(category.get("id") or ""),
                    "name": str(category.get("name") or "Category"),
                    "count": int(summary.get("item_count") or 0),
                    "icon": category.get("icon"),
                    "sort_order": int(category.get("sort_order") or 0),
                }
            )
        cards.sort(key=lambda entry: (entry["sort_order"], entry["name"].lower()))
        return cards

    def _filtered_items(
        self,
        search: str,
        filters: dict[str, Any],
    ) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for item in self._clothing_items:
            searchable = " ".join(
                str(item.get(key) or "")
                for key in ["name", "brand", "category_name", "color", "season", "occasion", "notes"]
            ).lower()
            if search and search not in searchable:
                continue
            if filters.get("season") and str(item.get("season") or "") != filters["season"]:
                continue
            if filters.get("occasion") and str(item.get("occasion") or "") != filters["occasion"]:
                continue
            if filters.get("favorites_only") and not item.get("is_favorite"):
                continue
            items.append(item)
        return items

    def _filtered_outfits(
        self,
        search: str,
        filters: dict[str, Any],
    ) -> list[dict[str, Any]]:
        source_outfits = self._outfits if self._has_active_filters(search, filters) else self._outfits[:4]
        outfits: list[dict[str, Any]] = []
        for outfit in source_outfits:
            searchable = " ".join(
                [
                    str(outfit.get(key) or "")
                    for key in ["name", "description", "occasion", "season"]
                ]
                + [
                    str(value or "")
                    for item in outfit.get("clothing_items") or []
                    for value in [
                        item.get("name"),
                        item.get("brand"),
                        item.get("category_name"),
                        item.get("color"),
                    ]
                ]
            ).lower()
            if search and search not in searchable:
                continue
            if filters.get("season") and str(outfit.get("season") or "") != filters["season"]:
                continue
            if filters.get("occasion") and str(outfit.get("occasion") or "") != filters["occasion"]:
                continue
            if filters.get("favorites_only") and not outfit.get("is_favorite"):
                continue
            outfits.append(outfit)
        return outfits[:4]

    def _run_section(self, *, task_name: str, operation, on_success) -> None:
        if not self._view_is_alive():
            return

        worker = _DashboardWorker(operation)
        thread = QThread()
        worker.moveToThread(thread)
        self._workers.append(worker)
        self._threads.append(thread)

        finisher = _DashboardTaskFinisher(
            presenter=self,
            worker=worker,
            thread=thread,
            on_success=on_success,
            task_name=task_name,
            parent=self.view,
        )

        queued = Qt.ConnectionType.QueuedConnection
        thread.started.connect(worker.run, queued)
        worker.finished.connect(finisher.handle_success, queued)
        worker.failed.connect(finisher.handle_failure, queued)
        worker.finished.connect(finisher.quit_thread, queued)
        worker.failed.connect(finisher.quit_thread, queued)
        thread.finished.connect(finisher.release_task, queued)
        thread.start()

    def _release_worker(self, worker: _DashboardWorker, thread: QThread) -> None:
        if worker in self._workers:
            self._workers.remove(worker)
        if thread in self._threads:
            self._threads.remove(thread)
        worker.deleteLater()
        thread.deleteLater()

    def _view_is_alive(self) -> bool:
        return isValid(self.view)

    @staticmethod
    def _has_active_filters(search: str, filters: dict[str, Any]) -> bool:
        return bool(search) or bool(filters.get("season")) or bool(filters.get("occasion")) or bool(
            filters.get("favorites_only")
        )

    def has_unfinished_stylist_conversation(self) -> bool:
        conversations = self.model.load_conversations()
        for conversation in conversations:
            if int(conversation.get("message_count") or 0) > 0:
                return True
        return False
