"""Outfits desktop presenter."""

from collections.abc import Callable
from typing import Any

from core.api_client import ApiClientError
from core.api_errors import surface_api_error

from modules.outfits.model import OutfitsModel
from modules.outfits.view import OutfitsView
from shared.base import BasePresenter


class OutfitsPresenter(BasePresenter[OutfitsView, OutfitsModel]):
    """Coordinate outfits view events and backend data."""

    def __init__(
        self,
        view: OutfitsView,
        model: OutfitsModel,
        on_notify: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(view, model)
        self._on_notify = on_notify
        self._outfits: list[dict[str, Any]] = []
        self._categories: list[dict[str, Any]] = []
        self._clothing_items: list[dict[str, Any]] = []
        self._total = 0

        self.view.search_changed.connect(self._handle_search_changed)
        self.view.filters_changed.connect(self.load)
        self.view.create_requested.connect(self._handle_create_requested)
        self.view.edit_requested.connect(self._handle_edit_requested)
        self.view.delete_requested.connect(self._handle_delete_requested)
        self.view.duplicate_requested.connect(self._handle_duplicate_requested)
        self.load()

    def load(self) -> None:
        """Load categories, clothing items, and outfits."""
        self.view.set_loading(True)
        self.view.clear_error()

        try:
            self._categories = self.model.list_categories()
            self._clothing_items = self.model.list_clothing_items()
            self._outfits, self._total = self.model.list_outfits(self.view.current_filters())
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc)
        else:
            self.view.set_reference_data(self._categories, self._clothing_items)
            self._render_visible_outfits()
        finally:
            self.view.set_loading(False)

    def _handle_search_changed(self, _value: str) -> None:
        self._render_visible_outfits()

    def _handle_create_requested(self) -> None:
        result = self.view.open_outfit_dialog(
            self._categories,
            self._clothing_items,
        )
        if result is None:
            return
        payload, clothing_item_ids = result
        self._mutate(
            lambda: self.model.create_outfit(payload, clothing_item_ids),
        )

    def _handle_edit_requested(self, outfit: dict[str, Any]) -> None:
        try:
            full_outfit = self.model.get_outfit(str(outfit["id"]))
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc)
            return

        result = self.view.open_outfit_dialog(
            self._categories,
            self._clothing_items,
            full_outfit,
        )
        if result is None:
            return
        payload, clothing_item_ids = result
        outfit_id = str(outfit["id"])
        self._mutate(
            lambda: self.model.update_outfit(outfit_id, payload, clothing_item_ids),
        )

    def _handle_delete_requested(self, outfit: dict[str, Any]) -> None:
        if not self.view.confirm_delete(outfit):
            return
        self._mutate(lambda: self.model.delete_outfit(str(outfit["id"])))

    def _handle_duplicate_requested(self, outfit: dict[str, Any]) -> None:
        self._mutate(lambda: self.model.duplicate_outfit(outfit))

    def open_outfit_by_id(self, outfit_id: str) -> None:
        """Open the outfit editor for a specific saved look."""
        outfit = next(
            (entry for entry in self._outfits if str(entry.get("id") or "") == outfit_id),
            None,
        )
        if outfit is None:
            try:
                outfit = self.model.get_outfit(outfit_id)
            except (ApiClientError, RuntimeError) as exc:
                surface_api_error(self.view, exc)
                return
        if outfit is not None:
            self._handle_edit_requested(outfit)

    def _mutate(self, operation) -> None:
        self.view.set_loading(True)
        self.view.clear_error()

        try:
            operation()
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc)
            self.view.set_loading(False)
            return

        self.load()
        if self._on_notify is not None:
            self._on_notify("Outfit saved.")

    def _render_visible_outfits(self) -> None:
        search = self.view.search_text().strip().lower()
        if not search:
            visible_outfits = self._outfits
        else:
            visible_outfits = [
                outfit
                for outfit in self._outfits
                if search
                in " ".join(
                    str(outfit.get(key) or "")
                    for key in [
                        "name",
                        "description",
                        "occasion",
                        "season",
                        "style_label",
                        "color_strategy",
                    ]
                ).lower()
            ]

        self.view.render_outfits(
            visible_outfits,
            media_url_resolver=self.model.resolve_media_url,
            media_loader=self.model.load_media,
        )
