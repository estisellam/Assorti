"""Query dispatcher routing read-side CQRS queries to handlers."""

from collections.abc import Callable
from typing import Any, TypeVar

from app.cqrs.base import Query

TResult = TypeVar("TResult")


class QueryDispatcher:
    """Route query objects to their handlers without duplicating business logic."""

    def __init__(self) -> None:
        self._handlers: dict[type[Query[Any]], Callable[[Query[Any]], Any]] = {}

    def register(
        self,
        query_type: type[Query[Any]],
        handler: Callable[[Query[Any]], Any],
    ) -> None:
        """Register a handler callable for a query type."""
        self._handlers[query_type] = handler

    def execute(self, query: Query[TResult]) -> TResult:
        """Execute a query and return the handler result."""
        handler = self._handlers.get(type(query))
        if handler is None:
            raise TypeError(f"No handler registered for {type(query)!r}")
        return handler(query)

    def registered_queries(self) -> frozenset[type[Query[Any]]]:
        """Return the set of registered query types."""
        return frozenset(self._handlers)
