"""Provider errors. Never include API keys or image payloads in messages."""

from app.core.exceptions import AppError


class AIProviderError(AppError):
    """Base error for Vision / Fashion providers."""

    def __init__(self, *, code: str, message: str, status_code: int = 502) -> None:
        super().__init__(code=code, message=message, status_code=status_code)


class ProviderNotConfiguredError(AIProviderError):
    def __init__(self, provider: str) -> None:
        super().__init__(
            code="PROVIDER_NOT_CONFIGURED",
            message=f"{provider} is not configured.",
            status_code=503,
        )


class ProviderUnavailableError(AIProviderError):
    def __init__(self, provider: str) -> None:
        super().__init__(
            code="PROVIDER_UNAVAILABLE",
            message=f"{provider} is unavailable.",
            status_code=502,
        )


class ProviderTimeoutError(AIProviderError):
    def __init__(self, provider: str) -> None:
        super().__init__(
            code="PROVIDER_TIMEOUT",
            message=f"{provider} timed out.",
            status_code=504,
        )


class ProviderResponseError(AIProviderError):
    def __init__(self, provider: str, detail: str = "invalid response") -> None:
        super().__init__(
            code="PROVIDER_RESPONSE_ERROR",
            message=f"{provider} returned {detail}.",
            status_code=502,
        )
