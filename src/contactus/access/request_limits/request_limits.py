from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent

from .json_body import JsonBody
from .traffic import SubmissionRateLimiter


class RequestLimits:
    def __init__(self, app: ASGIApp, traffic: SubmissionRateLimiter) -> None:
        self._app = app
        self._rate_limiter = traffic

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self._app(scope, receive, send)
        request = Request(scope, receive)
        client_host = request.client.host if request.client else "unknown"
        if not self._rate_limiter.accepts(request.method, scope["path"], client_host):
            ContactEvent.record("traffic.rejected", "too-many-requests")
            await JSONResponse({"error": "Too many requests"}, 429)(scope, receive, send)
            return
        if request.method != "POST":
            return await self._app(scope, receive, send)
        try:
            body = await JsonBody.read(request)
        except ClientDisconnect:
            scope["contact.disconnected"] = True
            return
        except ContactError as exc:
            ContactEvent.record("validation.failed", exc.reason)
            await JSONResponse({"error": str(exc)}, exc.status)(scope, receive, send)
            return
        await self._app(scope, body.replay, send)
