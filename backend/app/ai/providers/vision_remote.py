"""Remote VisionProvider stub. No paid HTTP calls until a vendor is chosen."""

from __future__ import annotations

from app.ai.providers.exceptions import ProviderNotConfiguredError
from app.ai.providers.vision import VisualExtraction


class RemoteVisionProvider:
    """Placeholder for a cloud vision API behind the same contract."""

    name = "remote"

    def __init__(self, *, endpoint: str = "", api_key: str = "") -> None:
        self._endpoint = (endpoint or "").strip()
        self._api_key = (api_key or "").strip()

    def extract(self, image_bytes: bytes) -> VisualExtraction:
        del image_bytes
        raise ProviderNotConfiguredError("remote-vision")
