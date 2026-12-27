from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse

from contactus.observability.events import ContactEvent

from .errors import ContactError


class InvalidRequest:
    @staticmethod
    async def handle(request: Request, exc: Exception) -> JSONResponse:
        ContactEvent.record("validation.failed", "invalid-payload")
        if isinstance(exc, RequestValidationError) and any(
            e["type"] == "json_invalid" for e in exc.errors()
        ):
            return JSONResponse({"error": "Invalid payload"}, 400)
        return ContactError(400, "invalid-payload", "Invalid payload").response()
