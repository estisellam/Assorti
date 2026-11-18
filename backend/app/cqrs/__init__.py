"""Lightweight CQRS layer delegating to the existing service layer."""

from app.cqrs.dispatchers.command_dispatcher import CommandDispatcher
from app.cqrs.dispatchers.query_dispatcher import QueryDispatcher

__all__ = ["CommandDispatcher", "QueryDispatcher"]
