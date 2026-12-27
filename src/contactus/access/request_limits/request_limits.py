from starlette.requests import ClientDisconnect, Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent

from .traffic import Traffic

MAX_BYTES = 32768


class RequestLimits:
    def __init__(self, app: ASGIApp, traffic: Traffic) -> None:
        self._app = app
        self._traffic = traffic

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self._app(scope, receive, send)
        request = Request(scope, receive)
        client = request.client.host if request.client else "unknown"
        if not self._traffic.accepts(request.method, scope["path"], client):
            ContactEvent.record("traffic.rejected", "too-many-requests")
            await JSONResponse({"error": "Too many requests"}, 429)(scope, receive, send)
            return
        if request.method != "POST":
            return await self._app(scope, receive, send)
        try:
            body = await self._read_json(request)
        except ClientDisconnect:
            scope["contact.disconnected"] = True
            return
        except ContactError as exc:
            ContactEvent.record("validation.failed", exc.reason)
            await JSONResponse({"error": str(exc)}, exc.status)(scope, receive, send)
            return
        await self._app(scope, self._replay(body, receive), send)

    @staticmethod
    async def _read_json(request: Request) -> bytes:
        headers = request.headers
        if headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise ContactError(415, "unsupported-media-type", "Expected application/json")
        if headers.get("content-encoding", "identity").lower() != "identity":
            raise ContactError(415, "unsupported-encoding", "Unsupported request encoding")
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > MAX_BYTES:
                raise ContactError(413, "payload-too-large", "Payload too large")
            data.extend(chunk)
        return bytes(data)

    @staticmethod
    def _replay(body: bytes, receive: Receive) -> Receive:
        pending = True

        async def read() -> Message:
            nonlocal pending
            if pending:
                pending = False
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        return read
