"""Remote FashionReasoningProvider stub. No paid HTTP until a vendor is chosen."""

from __future__ import annotations

from app.ai.providers.exceptions import ProviderNotConfiguredError
from app.ai.providers.fashion import FashionPlan, FashionPlanRequest


class RemoteFashionProvider:
    name = "remote"

    def __init__(self, *, endpoint: str = "", api_key: str = "") -> None:
        self._endpoint = (endpoint or "").strip()
        self._api_key = (api_key or "").strip()

    def compose(self, request: FashionPlanRequest) -> FashionPlan:
        del request
        raise ProviderNotConfiguredError("remote-fashion")
