from typing import Literal

from fastapi import Request, Response
from pydantic import UUID4, BaseModel, ConfigDict, Field

from contactus.lib.errors import ContactError
from contactus.observability.journey import Journey


class JourneyEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: Literal["form-visited", "form-started", "form-submitted"]
    correlation_id: UUID4 = Field(alias="correlationId")
    sequence: int = Field(strict=True, ge=1, le=2147483647)

    @staticmethod
    async def record(body: "JourneyEvent", request: Request) -> Response:
        if request.headers.get("origin") not in request.app.state.journey_origins:
            raise ContactError(403, "forbidden-origin", "Forbidden")
        span = Journey.associate(request, body.correlation_id)
        span.add_event(body.event, {"contact.journey.sequence": body.sequence})
        return Response(status_code=204)
