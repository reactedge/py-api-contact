from starlette.requests import Request

from contactus.observability.route_trace import RouteTrace

from ..journey_event import JourneyEvent
from .submission_identifiers import SubmissionIdentifiers


class TelemetryObserver:
    def __init__(self, trace: RouteTrace) -> None:
        self._trace = trace

    def _correlate(self, correlation_id: str, origin: str) -> None:
        self._trace.correlate(correlation_id)
        self._trace.request.set_attribute("contact.journey.origin", origin)
        self._trace.route.set_attribute("contact.journey.origin", origin)
        self._trace.route.set_attribute("contact.journey.id", correlation_id)

    @classmethod
    def record_journey_event(cls, trace: RouteTrace, body: JourneyEvent, origin: str) -> None:
        journey = cls(trace)
        journey._correlate(str(body.correlation_id), origin)
        trace.route.set_attribute("journey.event", body.event)
        trace.route.set_attribute("journey.sequence", body.sequence)
        trace.route.add_event(body.event, {"contact.journey.sequence": body.sequence})

    @classmethod
    def for_submission(cls, request: Request, trace: RouteTrace) -> None:
        origin = request.headers.get("origin")
        if not origin or origin not in request.app.state.journey_origins:
            return
        ids = SubmissionIdentifiers.parse(request.query_params)
        if ids is None:
            return
        submission = cls(trace)
        submission._correlate(str(ids.correlation_id), origin)
        trace.route.set_attribute("submission.id", str(ids.submission_id))
        trace.route.set_attribute("contact.submission.id", str(ids.submission_id))
        # Receipt and acceptance must stay separately countable on successful requests.
        trace.request.set_attribute("journey.event", "api-received")
        trace.route.add_event("api-received")

    def failure(self) -> None:
        self._trace.route.set_attribute("submission.outcome", "error")

    def accepted(self) -> None:
        route = self._trace.route
        route.set_attribute("submission.outcome", "accepted")
        if self._trace.correlation_id:
            route.set_attribute("journey.event", "email-accepted")
            route.add_event("email-accepted")
