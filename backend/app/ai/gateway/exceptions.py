"""LLM gateway exceptions."""

from app.core.exceptions import AppError


class LLMGatewayError(AppError):
    """Base exception for LLM gateway failures."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int = 502,
    ) -> None:
        super().__init__(code=code, message=message, status_code=status_code)


class LLMConnectionError(LLMGatewayError):
    """Raised when the LLM provider cannot be reached."""

    def __init__(self) -> None:
        super().__init__(
            code="LLM_CONNECTION_ERROR",
            message="Could not connect to the language model provider.",
            status_code=502,
        )


class LLMTimeoutError(LLMGatewayError):
    """Raised when the LLM provider times out."""

    def __init__(self) -> None:
        super().__init__(
            code="LLM_TIMEOUT_ERROR",
            message="The language model provider timed out.",
            status_code=504,
        )


class LLMLockTimeoutError(LLMTimeoutError):
    """The local inference queue was busy; no provider request was sent."""

    def __init__(self) -> None:
        LLMGatewayError.__init__(
            self, code="LLM_TIMEOUT_ERROR", status_code=504,
            message="The language model is busy. Please try again shortly.",
        )


class LLMCancelledError(LLMGatewayError):
    """Raised when the user stops generation before the model finishes."""

    def __init__(self) -> None:
        super().__init__(
            code="LLM_CANCELLED",
            message="The language model request was cancelled.",
            status_code=499,
        )


class LLMResponseError(LLMGatewayError):
    """Raised when the LLM provider returns an invalid response."""

    def __init__(self, message: str = "The language model returned an invalid response.") -> None:
        super().__init__(
            code="LLM_RESPONSE_ERROR",
            message=message,
            status_code=502,
        )
