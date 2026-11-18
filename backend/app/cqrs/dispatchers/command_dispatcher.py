"""Command dispatcher routing write-side CQRS commands to handlers."""

from collections.abc import Callable
from typing import Any

from app.cqrs.base import Command


class CommandDispatcher:
    """Route command objects to their handlers without duplicating business logic."""

    def __init__(self) -> None:
        self._handlers: dict[type[Command], Callable[[Command], Any]] = {}

    def register(
        self,
        command_type: type[Command],
        handler: Callable[[Command], Any],
    ) -> None:
        """Register a handler callable for a command type."""
        self._handlers[command_type] = handler

    def execute(self, command: Command) -> Any:
        """Execute a command and return the handler result."""
        handler = self._handlers.get(type(command))
        if handler is None:
            raise TypeError(f"No handler registered for {type(command)!r}")
        return handler(command)

    def registered_commands(self) -> frozenset[type[Command]]:
        """Return the set of registered command types."""
        return frozenset(self._handlers)
