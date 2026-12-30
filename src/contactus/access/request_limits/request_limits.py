from starlette._utils import get_route_path
from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent

from .json_body import JsonBody
from .traffic import Traffic


class RequestLimits:
    def __init__(self, app: ASGIApp, traffic: dict[str, Traffic]) -> None:
        self._app = app
        self._traffic = traffic

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self._app(scope, receive, send)
        request = Request(scope, receive)
        client = request.client.host if request.client else "unknown"
        if request.method != "POST":
            return await self._app(scope, receive, send)
        policy = self._traffic.get(get_route_path(scope))
        if policy and not policy.accepts(client):
            ContactEvent.record("traffic.rejected", "too-many-requests")
            await JSONResponse({"error": "Too many requests"}, 429)(scope, receive, send)
            return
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
