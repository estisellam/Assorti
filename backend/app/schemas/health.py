"""Health check response schema."""

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response body for the health check endpoint."""

    status: str = Field(..., examples=["healthy"])
    version: str = Field(..., examples=["1.0.0"])
    database: str = Field(..., examples=["connected"])
    routing_revision: str = Field(default="", examples=["2026-09-25-closure"])
