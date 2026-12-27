from fastapi import Request
from starlette.responses import JSONResponse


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

    @staticmethod
    async def handle(request: Request, exc: Exception) -> JSONResponse:
        if not isinstance(exc, ContactError) or exc.status == 500:
            return JSONResponse({"error": "Unable to process request"}, 500)
        return exc.response()
