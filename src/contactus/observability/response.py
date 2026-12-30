from starlette.datastructures import MutableHeaders
from starlette.types import Message, Send

from .events import ContactEvent
from .operation import Operation


class ObservedResponse:
    def __init__(self, send: Send) -> None:
        self._send = send
        self._status = 500

    async def send(self, message: Message) -> None:
        if message["type"] == "http.response.start":
            self._status = message["status"]
            MutableHeaders(scope=message)["Cache-Control"] = "no-store"
        await self._send(message)

    def finish(self, *operations: Operation, disconnected: bool) -> None:
        for operation in operations:
            operation.complete(self._status, disconnected=disconnected)
        ContactEvent.record(
            "api.succeeded" if self._status < 400 and not disconnected else "api.failed",
            "client-disconnected" if disconnected else "",
        )
