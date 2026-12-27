from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from contactus.observability.events import event


class ContactError(Exception):
    def __init__(
        self, status: int, reason: str, message: str, errors: list[str] | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.reason = reason
        self.errors = errors


async def contact_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, ContactError) or exc.status == 500:
        return JSONResponse({"error": "Unable to process request"}, 500)
    return failure(exc)


def failure(error: ContactError) -> JSONResponse:
    body: dict[str, object] = {"error": str(error), "reason": error.reason}
    if error.errors is not None:
        body["errors"] = error.errors
    return JSONResponse(body, status_code=error.status)


async def invalid_request(request: Request, exc: Exception) -> JSONResponse:

    event("validation.failed", "invalid-payload")
    if isinstance(exc, RequestValidationError) and any(
        e["type"] == "json_invalid" for e in exc.errors()
    ):
        return JSONResponse({"error": "Invalid payload"}, 400)
    return failure(ContactError(400, "invalid-payload", "Invalid payload"))
