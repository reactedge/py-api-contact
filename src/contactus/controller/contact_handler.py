from fastapi import Request

from contactus.lib.errors import ContactError
from contactus.model.contact.contracts import ContactRequest, Success
from contactus.model.contact.submission import ContactSubmission
from contactus.observability.events import event


class ContactHandler:
    def __init__(self, submission: ContactSubmission):
        self._submission = submission

    async def send(self, body: ContactRequest, request: Request) -> Success:
        try:
            await self._submission.submit(body, request.headers.get("origin"))
        except ContactError:
            raise
        except Exception:
            event("processing.failed", "internal-error")
            raise ContactError(500, "internal-error", "Unable to process request") from None
        finally:
            if await request.is_disconnected():
                request.scope["contact.disconnected"] = True
        return Success()


async def get_handler(request: Request) -> ContactHandler:
    return ContactHandler(request.app.state.submission)
