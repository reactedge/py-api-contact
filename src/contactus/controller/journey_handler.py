from fastapi import Request, Response

from contactus.lib.errors import ContactError
from contactus.observability.route_trace import RouteTrace

from .contact_handler.telemetry_observer import TelemetryObserver
from .journey_event import JourneyEvent


class JourneyHandler:
    @staticmethod
    async def record(body: JourneyEvent, request: Request) -> Response:
        origin = request.headers.get("origin")
        if not origin or origin not in request.app.state.journey_origins:
            raise ContactError(403, "forbidden-origin", "Forbidden")
        TelemetryObserver.record_journey_event(RouteTrace.current(), body, origin)
        return Response(status_code=204)
