from typing import Literal

from pydantic import UUID4, BaseModel, ConfigDict, Field


class JourneyEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    correlation_id: UUID4 = Field(alias="correlationId")
    sequence: int = Field(strict=True, ge=1, le=2147483647)
    event: Literal["form-visited", "form-started", "form-submitted"]
