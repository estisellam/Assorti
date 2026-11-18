"""Logging configuration for the desktop application."""

import logging


def setup_logging(level: str = "INFO") -> None:
    """Configure root logging for the desktop process."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
