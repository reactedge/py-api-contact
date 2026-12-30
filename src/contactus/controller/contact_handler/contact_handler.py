from typing import Annotated

from fastapi import Depends, Request

from contactus.lib.errors import ContactError
from contactus.lib.lifespan import Lifespan
from contactus.model.contact.contracts import ContactRequest, Success
from contactus.model.contact.submission import ContactSubmission
from contactus.observability.events import ContactEvent
from contactus.observability.route_trace import RouteTrace

from .telemetry_observer import TelemetryObserver

get_submission = Lifespan.submission


class ContactHandler:
    @staticmethod
    async def send_message(
        body: ContactRequest,
        request: Request,
        submission: Annotated[ContactSubmission, Depends(get_submission)],
    ) -> Success:
        telemetry = TelemetryObserver(RouteTrace.current())
        try:
            await submission.submit(body, request.headers.get("origin"))
            telemetry.accepted()
        except ContactError:
            telemetry.failure()
            raise
        except Exception:
            telemetry.failure()
            ContactEvent.record("processing.failed", "internal-error")
            raise ContactError(500, "internal-error", "Unable to process request") from None
        finally:
            if await request.is_disconnected():
                request.scope["contact.disconnected"] = True
        return Success()
