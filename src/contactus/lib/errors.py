from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from contactus.observability.events import ContactEvent


class ContactError(Exception):
    def __init__(
        self, status: int, reason: str, message: str, errors: list[str] | None = None
    ) -> None:
        super().__init__(message)
        self.status = status
        self.reason = reason
        self.errors = errors

    def response(self) -> JSONResponse:
        body: dict[str, object] = {"error": str(self), "reason": self.reason}
        if self.errors is not None:
            body["errors"] = self.errors
        return JSONResponse(body, status_code=self.status)


async def contact_error(request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, ContactError) or exc.status == 500:
        return JSONResponse({"error": "Unable to process request"}, 500)
    return exc.response()


async def invalid_request(request: Request, exc: Exception) -> JSONResponse:
    ContactEvent.record("validation.failed", "invalid-payload")
    if isinstance(exc, RequestValidationError) and any(
        e["type"] == "json_invalid" for e in exc.errors()
    ):
        return JSONResponse({"error": "Invalid payload"}, 400)
    return ContactError(400, "invalid-payload", "Invalid payload").response()
