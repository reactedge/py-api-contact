from typing import Self

from opentelemetry import trace
from pydantic import UUID4, BaseModel, ConfigDict, Field, ValidationError
from starlette.requests import Request


class Journey(BaseModel):
    """Client IDs only associate traces. They never authorise or deduplicate an enquiry."""

    model_config = ConfigDict(frozen=True)
    correlation_id: UUID4 = Field(alias="correlationId")
    submission_id: UUID4 = Field(alias="submissionId")

    @classmethod
    def from_request(cls, request: Request) -> Self | None:
        if request.headers.get("origin") not in request.app.state.journey_origins:
            return None
        params = request.query_params
        if any(len(params.getlist(key)) != 1 for key in ("correlationId", "submissionId")):
            return None
        try:
            ids = cls.model_validate(dict(params))
        except ValidationError:
            return None
        return ids if ids.correlation_id != ids.submission_id else None

    @staticmethod
    def associate(request: Request, correlation_id: UUID4) -> trace.Span:
        span = trace.get_current_span()
        span.set_attribute("correlation.id", str(correlation_id))
        span.set_attribute("contact.journey.id", str(correlation_id))
        span.set_attribute("contact.journey.origin", request.headers["origin"])
        return span

    @classmethod
    def received(cls, request: Request) -> None:
        ids = cls.from_request(request)
        if ids is None:
            return
        span = cls.associate(request, ids.correlation_id)
        span.set_attribute("contact.submission.id", str(ids.submission_id))
        span.add_event("api-received")
        request.scope["contact.journey"] = True

    @staticmethod
    def accepted(request: Request) -> None:
        if request.scope.get("contact.journey"):
            trace.get_current_span().add_event("email-accepted")
