"""Wardrobe desktop presenter."""

from collections.abc import Callable
from typing import Any

from core.api_client import ApiClientError
from core.api_errors import surface_api_error

from modules.wardrobe.model import WardrobeModel
from modules.wardrobe.view import WardrobeView
from shared.base import BasePresenter


class WardrobePresenter(BasePresenter[WardrobeView, WardrobeModel]):
    """Coordinate wardrobe view events and backend data."""

    def __init__(
        self,
        view: WardrobeView,
        model: WardrobeModel,
        on_notify: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(view, model)
        self._on_notify = on_notify
        self._items: list[dict[str, Any]] = []
        self._categories: list[dict[str, Any]] = []
        self.view.refresh_requested.connect(self.load)
        self.view.search_changed.connect(self._handle_search_changed)
        self.view.filters_changed.connect(self._handle_filters_changed)
        self.view.add_requested.connect(self._handle_add_requested)
        self.view.edit_requested.connect(self._handle_edit_requested)
        self.view.delete_requested.connect(self._handle_delete_requested)
        self.load()

    def load(self) -> None:
        """Load categories and wardrobe items."""
        self.view.set_loading(True)
        self.view.clear_error()

        try:
            self._categories = self.model.list_categories()
            self._items = self.model.list_items(self.view.current_filters())
            outfit_count = self.model.count_outfits()
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc)
        else:
            self.view.set_categories(self._categories)
            self.view.set_outfit_count(outfit_count)
            self._render_visible_items()
        finally:
            self.view.set_loading(False)

    def _handle_search_changed(self, _value: str) -> None:
        self._render_visible_items()

    def _handle_filters_changed(self) -> None:
        self.load()

    def _handle_add_requested(self) -> None:
        result = self.view.open_item_dialog(self._categories)
        if result is None:
            return

        payload, image_path = result
        self._mutate(
            lambda: self.model.create_item(payload, image_path),
            review_metadata=image_path is not None,
        )

    def _handle_edit_requested(self, item: dict[str, Any]) -> None:
        result = self.view.open_item_dialog(self._categories, item)
        if result is None:
            return

        payload, image_path = result
        item_id = str(item["id"])
        self._mutate(
            lambda: self.model.update_item(item_id, payload, image_path),
            review_metadata=image_path is not None,
        )

    def _handle_delete_requested(self, item: dict[str, Any]) -> None:
        if not self.view.confirm_delete(item):
            return
        self._mutate(lambda: self.model.delete_item(str(item["id"])))

    def open_item_by_id(self, item_id: str) -> None:
        """Open the clothing detail dialog for a specific item."""
        item = next(
            (entry for entry in self._items if str(entry.get("id") or "") == item_id),
            None,
        )
        if item is None:
            try:
                item = self.model.get_item(item_id)
            except (ApiClientError, RuntimeError) as exc:
                surface_api_error(self.view, exc)
                return
        if item is not None:
            self._handle_edit_requested(item)

    def _mutate(self, operation, *, review_metadata: bool = False) -> None:
        self.view.set_loading(True)
        self.view.clear_error()

        try:
            item = operation()
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc)
            self.view.set_loading(False)
            return

        self.load()
        if self._on_notify is not None:
            self._on_notify("Wardrobe updated.")
        if review_metadata and isinstance(item, dict):
            self._maybe_review_metadata(item)

    def _maybe_review_metadata(self, item: dict[str, Any]) -> None:
        if item.get("analysis_status") != "pending_review":
            return
        result = self.view.open_metadata_review_dialog(item)
        if result is None:
            return
        action, metadata = result
        item_id = str(item["id"])
        try:
            if action == "reanalyze":
                reviewed_item = self.model.reanalyze_item(item_id)
            else:
                reviewed_item = self.model.update_fashion_metadata(item_id, metadata)
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc)
            return
        self.load()
        if reviewed_item.get("analysis_status") == "pending_review" and action == "reanalyze":
            self._maybe_review_metadata(reviewed_item)

    def _render_visible_items(self) -> None:
        search = self.view.search_text().strip().lower()
        if not search:
            visible_items = self._items
        else:
            visible_items = [
                item
                for item in self._items
                if search
                in " ".join(
                    str(item.get(key) or "")
                    for key in [
                        "name",
                        "brand",
                        "category_name",
                        "color",
                        "season",
                        "occasion",
                    ]
                ).lower()
            ]

        self.view.render_items(
            visible_items,
            media_url_resolver=self.model.resolve_media_url,
            media_loader=self.model.load_media,
        )
