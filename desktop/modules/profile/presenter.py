"""Profile desktop presenter."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from collections.abc import Callable

from core.api_client import ApiClientError
from core.api_errors import surface_api_error
from core.auth_session import AuthSession

from modules.profile.model import ProfileModel, profile_form_from_user
from modules.profile.view import ProfileView
from shared.base import BasePresenter


class ProfilePresenter(BasePresenter[ProfileView, ProfileModel]):
    """Coordinate profile view events and backend data."""

    def __init__(
        self,
        view: ProfileView,
        model: ProfileModel,
        session: AuthSession,
        on_user_updated: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(view, model)
        self._session = session
        self._user: dict[str, Any] | None = None
        self._on_user_updated = on_user_updated

        self.view.save_profile_requested.connect(self._handle_save_profile)
        self.view.change_password_requested.connect(self._handle_change_password)
        self.view.avatar_upload_requested.connect(self._handle_avatar_upload)
        self.view.avatar_remove_requested.connect(self._handle_avatar_remove)
        self.load()

    def load(self) -> None:
        """Load the authenticated user's profile."""
        self.view.set_loading(True)
        self.view.clear_page_error()

        try:
            self._user = self.model.get_profile()
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc, method_name="show_page_error")
        else:
            self._render_profile()
        finally:
            self.view.set_loading(False)

    def _render_profile(self) -> None:
        if self._user is None:
            return
        self.view.render_profile(
            self._user,
            profile_form_from_user(self._user),
            media_url_resolver=self.model.resolve_media_url,
            media_loader=self.model.load_media,
        )

    def _handle_save_profile(self, payload: dict[str, Any]) -> None:
        self.view.clear_profile_feedback()
        self.view.set_saving_profile(True)

        try:
            updated_user = self.model.update_profile(payload)
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc, method_name="show_profile_error")
        else:
            self._user = updated_user
            self._session.refresh(updated_user)
            self._render_profile()
            self.view.show_profile_success("Profile updated successfully.")
            self._notify_user_updated()
        finally:
            self.view.set_saving_profile(False)

    def _handle_change_password(self, payload: dict[str, str]) -> None:
        self.view.clear_password_feedback()
        self.view.set_changing_password(True)

        try:
            self.model.change_password(
                payload["current_password"],
                payload["new_password"],
            )
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc, method_name="show_password_error")
        else:
            self.view.clear_password_fields()
            self.view.show_password_success("Password updated successfully.")
        finally:
            self.view.set_changing_password(False)

    def _handle_avatar_upload(self, image_path: Path) -> None:
        self.view.set_avatar_loading(True)
        self.view.clear_banner_error()

        try:
            updated_user = self.model.upload_avatar(image_path)
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc, method_name="show_banner_error")
        else:
            self._user = updated_user
            self._session.refresh(updated_user)
            self._render_profile()
            self._notify_user_updated()
        finally:
            self.view.set_avatar_loading(False)

    def _handle_avatar_remove(self) -> None:
        self.view.set_avatar_loading(True)
        self.view.clear_banner_error()

        try:
            updated_user = self.model.delete_avatar()
        except (ApiClientError, RuntimeError) as exc:
            surface_api_error(self.view, exc, method_name="show_banner_error")
        else:
            self._user = updated_user
            self._session.refresh(updated_user)
            self._render_profile()
            self._notify_user_updated()
        finally:
            self.view.set_avatar_loading(False)

    def _notify_user_updated(self) -> None:
        if self._on_user_updated is not None:
            self._on_user_updated()
