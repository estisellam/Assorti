"""Recommendation feedback API."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.dependencies import (
    CurrentUser,
    get_clothing_item_repository,
    get_conversation_repository,
    get_user_repository,
    require_terms_accepted,
)
from app.database.database import get_db
from app.models.recommendation_event import RecommendationEvent
from app.repositories.clothing_item_repository import ClothingItemRepository
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.user_repository import UserRepository
from app.ai.styling.personalization import signals_from_events

router = APIRouter(
    prefix="/recommendations",
    tags=["recommendations"],
    dependencies=[Depends(require_terms_accepted)],
)

_RATING_EVENT = {
    "up": "OUTFIT_LIKED",
    "down": "OUTFIT_DISLIKED",
    "heart": "OUTFIT_SAVED",
}


class RecommendationFeedbackRequest(BaseModel):
    """User rating for a generated look."""

    rating: Literal["up", "down", "heart"]
    conversation_id: UUID | None = None
    item_ids: list[UUID] = Field(default_factory=list)


class RecommendationFeedbackResponse(BaseModel):
    """Acknowledgement that feedback was stored."""

    success: bool = True


@router.post(
    "/feedback",
    response_model=RecommendationFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record feedback on an outfit recommendation",
)
def submit_recommendation_feedback(
    payload: RecommendationFeedbackRequest,
    current_user: CurrentUser,
    conversation_repository: Annotated[
        ConversationRepository,
        Depends(get_conversation_repository),
    ],
    clothing_item_repository: Annotated[
        ClothingItemRepository,
        Depends(get_clothing_item_repository),
    ],
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
    db: Annotated[Session, Depends(get_db)],
) -> RecommendationFeedbackResponse:
    """Persist thumbs / heart feedback on the conversation and a durable event."""
    colors: list[str] = []
    for item_id in payload.item_ids:
        item = clothing_item_repository.get_by_id_and_user(item_id, current_user.id)
        if item is None:
            continue
        color = (item.color or "").lower()
        meta = item.fashion_metadata if isinstance(item.fashion_metadata, dict) else {}
        if meta.get("primary_color"):
            color = str(meta.get("primary_color")).lower()
        if color:
            colors.append(color)
    primary_color = colors[0] if colors else None
    event = RecommendationEvent(
        user_id=current_user.id,
        event_type=_RATING_EVENT[payload.rating],
        conversation_id=payload.conversation_id,
        item_ids=[str(item_id) for item_id in payload.item_ids],
        context={
            "rating": payload.rating,
            "primary_color": primary_color,
            "colors": colors,
            "fashion_prompt_version": None,
        },
    )
    db.add(event)
    db.flush()
    events = (
        db.query(RecommendationEvent)
        .filter(RecommendationEvent.user_id == current_user.id)
        .order_by(RecommendationEvent.created_at.desc())
        .limit(80)
        .all()
    )
    prefs = dict(current_user.style_preferences or {})
    previous = {
        (str(entry.get("dimension")), str(entry.get("value")), str(entry.get("direction"))): entry
        for entry in (prefs.get("adele_learned") or [])
        if isinstance(entry, dict)
    }
    learned = [
        {
            "dimension": signal.dimension,
            "value": signal.value,
            "direction": signal.direction,
            "confidence": signal.confidence,
            "evidence_count": signal.evidence_count,
            "suppressed": bool(
                (previous.get((signal.dimension, signal.value, signal.direction)) or {}).get("suppressed")
            ),
            "confirmed": bool(
                (previous.get((signal.dimension, signal.value, signal.direction)) or {}).get("confirmed")
            ),
        }
        for signal in signals_from_events(events)
        if signal.evidence_count >= 1
    ]
    prefs["adele_learned"] = learned
    user_repository.update_profile(
        current_user,
        email=current_user.email,
        display_name=current_user.display_name,
        style_preferences=prefs,
    )
    db.commit()
    if payload.conversation_id is None:
        return RecommendationFeedbackResponse(success=True)
    conversation = conversation_repository.get_by_id_and_user(
        payload.conversation_id,
        current_user.id,
    )
    if conversation is None:
        return RecommendationFeedbackResponse(success=True)
    state = dict(conversation.session_state or {})
    entries = list(state.get("recommendation_feedback") or [])
    entries.append(
        {
            "rating": payload.rating,
            "item_ids": [str(item_id) for item_id in payload.item_ids],
        }
    )
    state["recommendation_feedback"] = entries
    conversation_repository.update_session_state(conversation, state)
    return RecommendationFeedbackResponse(success=True)


class LearnedSignalReview(BaseModel):
    dimension: str
    value: str
    confirmed: bool


class HardConstraintPatch(BaseModel):
    no_heels: bool | None = None


@router.post("/learned-signals/review")
def review_learned_signal(
    payload: LearnedSignalReview,
    current_user: CurrentUser,
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
) -> RecommendationFeedbackResponse:
    prefs = dict(current_user.style_preferences or {})
    learned = list(prefs.get("adele_learned") or [])
    next_learned = []
    for entry in learned:
        if not isinstance(entry, dict):
            continue
        if entry.get("dimension") == payload.dimension and entry.get("value") == payload.value:
            entry = dict(entry)
            entry["confirmed"] = payload.confirmed
            entry["suppressed"] = not payload.confirmed
        next_learned.append(entry)
    prefs["adele_learned"] = next_learned
    user_repository.update_profile(
        current_user,
        email=current_user.email,
        display_name=current_user.display_name,
        style_preferences=prefs,
    )
    return RecommendationFeedbackResponse(success=True)


@router.patch("/constraints")
def patch_hard_constraints(
    payload: HardConstraintPatch,
    current_user: CurrentUser,
    user_repository: Annotated[UserRepository, Depends(get_user_repository)],
) -> RecommendationFeedbackResponse:
    prefs = dict(current_user.style_preferences or {})
    hard = dict(prefs.get("hard_constraints") or {})
    if payload.no_heels is not None:
        hard["no_heels"] = payload.no_heels
    prefs["hard_constraints"] = hard
    user_repository.update_profile(
        current_user,
        email=current_user.email,
        display_name=current_user.display_name,
        style_preferences=prefs,
    )
    return RecommendationFeedbackResponse(success=True)

