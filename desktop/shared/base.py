"""Reusable MVP base classes for desktop modules."""

from __future__ import annotations

from typing import Generic, TypeVar

from PySide6.QtWidgets import QWidget

ViewT = TypeVar("ViewT", bound="BaseView")
ModelT = TypeVar("ModelT", bound="BaseModel")


class BaseView(QWidget):
    """Base class for desktop views."""

    route_name: str = ""
    page_title: str = ""


class BaseModel:
    """Base class for desktop module models."""


class BasePresenter(Generic[ViewT, ModelT]):
    """Base class for desktop module presenters."""

    def __init__(self, view: ViewT, model: ModelT) -> None:
        super().__init__()
        self.view = view
        self.model = model
