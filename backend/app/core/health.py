"""Infrastructure health check helpers."""

from app.config.settings import settings
from app.database.database import check_database_connection
from app.ai.styling.style_question import ROUTING_REVISION


def get_database_status() -> str:
    """Return the current database connectivity status."""
    return "connected" if check_database_connection() else "disconnected"


def get_health_payload() -> dict[str, str]:
    """Build the health check response payload."""
    database_status = get_database_status()
    is_healthy = database_status == "connected"

    return {
        "status": "healthy" if is_healthy else "unhealthy",
        "version": settings.app_version,
        "database": database_status,
        "routing_revision": ROUTING_REVISION,
    }
