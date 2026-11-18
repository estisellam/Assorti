"""Desktop navigation manager."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QWidget


ViewFactory = Callable[[], QWidget]


class NavigationManager:
    """Switch views inside one MainWindow central content area."""

    def __init__(self) -> None:
        self._routes: dict[str, ViewFactory] = {}
        self._cached_views: dict[str, QWidget] = {}
        self._current_route: str | None = None
        self._content_host: QWidget | None = None

    @property
    def current_route(self) -> str | None:
        """Return the active route name."""
        return self._current_route

    def set_content_host(self, content_host: QWidget) -> None:
        """Register the MainWindow content host."""
        self._content_host = content_host

    def register(self, route_name: str, factory: ViewFactory) -> None:
        """Register a route factory for future navigation."""
        self._routes[route_name] = factory

    def get_cached_view(self, route_name: str) -> QWidget | None:
        """Return a cached view for a route, if one exists."""
        return self._cached_views.get(route_name)

    def has_route(self, route_name: str) -> bool:
        """Return True when a route factory has been registered."""
        return route_name in self._routes

    def navigate(self, route_name: str) -> QWidget:
        """Switch the central content to a registered view."""
        if self._content_host is None:
            raise RuntimeError("Navigation content host has not been configured.")

        try:
            factory = self._routes[route_name]
        except KeyError as exc:
            raise ValueError(f"Unknown desktop route: {route_name}") from exc

        if route_name in self._cached_views:
            view = self._cached_views[route_name]
        else:
            view = factory()
            self._cached_views[route_name] = view

        layout = self._content_host.layout()
        if layout is None:
            raise RuntimeError("Navigation content host must have a layout.")

        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.hide()

        layout.addWidget(view)
        view.show()
        self._current_route = route_name
        return view

    def reset(self) -> None:
        """Clear cached views and route state after sign-out."""
        for view in self._cached_views.values():
            view.setParent(None)
            view.deleteLater()
        self._cached_views.clear()
        self._current_route = None

        if self._content_host is None:
            return

        layout = self._content_host.layout()
        if layout is None:
            return

        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.hide()
