from opentelemetry import trace
from starlette.datastructures import MutableHeaders
from starlette.types import Message, Send

from ..events import ContactEvent


class ObservedResponse:
    def __init__(self, send: Send) -> None:
        self._send = send
        self._status_code = 500

    async def send(self, message: Message) -> None:
        if message["type"] == "http.response.start":
            self._status_code = message["status"]
            MutableHeaders(scope=message)["Cache-Control"] = "no-store"
        await self._send(message)

    def finish(self, span: trace.Span, *, disconnected: bool) -> None:
        succeeded = self._status_code < 400 and not disconnected
        span.set_attribute("http.response.status_code", self._status_code)
        span.set_status(trace.StatusCode.OK if succeeded else trace.StatusCode.ERROR)
        ContactEvent.record(
            "api.succeeded" if succeeded else "api.failed",
            "client-disconnected" if disconnected else "",
        )
