"""CQRS base types for command and query objects."""

from typing import Protocol, TypeVar

TResult = TypeVar("TResult", covariant=True)


class Command(Protocol):
    """Marker protocol for write-side command objects."""


class Query(Protocol[TResult]):
    """Marker protocol for read-side query objects."""


class CommandHandler(Protocol):
    """Handler contract for a single command type."""

    def handle(self, command: Command) -> object:
        """Execute the command and return the result."""


class QueryHandler(Protocol[TResult]):
    """Handler contract for a single query type."""

    def handle(self, query: Query[TResult]) -> TResult:
        """Execute the query and return the result."""
