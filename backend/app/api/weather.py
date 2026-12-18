"""Current weather for the signed-in user's city."""

from typing import Annotated

from app.core.dependencies import require_terms_accepted
from app.core.rate_limit import limit
from app.models.user import User
from app.services.weather_service import weather_service
from fastapi import APIRouter, Depends
from pydantic import BaseModel

router = APIRouter(prefix="/weather", tags=["weather"])


class WeatherResponse(BaseModel):
    """Weather payload; available is false when there is no city or no data."""

    available: bool
    city: str | None = None
    temperature_c: float | None = None
    condition: str | None = None


def _profile_city(user: User) -> str:
    profile = (user.style_preferences or {}).get("profile")
    if isinstance(profile, dict):
        value = profile.get("city")
        if isinstance(value, str):
            return value.strip()
    return ""


@router.get(
    "",
    response_model=WeatherResponse,
    summary="Current weather for the profile city",
    dependencies=[Depends(limit("weather", 30, 60))],
)
def get_weather(
    current_user: Annotated[User, Depends(require_terms_accepted)],
) -> WeatherResponse:
    """Return the current weather, or available=false without failing."""
    city = _profile_city(current_user)
    if not city:
        return WeatherResponse(available=False)
    snapshot = weather_service.get_current(city)
    if snapshot is None:
        return WeatherResponse(available=False)
    return WeatherResponse(
        available=True,
        city=snapshot.city,
        temperature_c=snapshot.temperature_c,
        condition=snapshot.condition,
    )
