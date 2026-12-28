from typing import Self

from starlette.requests import Request
from starlette.types import Message, Receive

from contactus.lib.errors import ContactError

from .json_headers import JsonHeaders


class JsonBody:
    """Buffer one bounded request and forward subsequent disconnect messages."""

    _MAX_BYTES = 32 * 1024

    def __init__(self, data: bytes, receive: Receive) -> None:
        self._body_bytes: bytes | None = data
        self._receive = receive

    @classmethod
    async def read(cls, request: Request) -> Self:
        JsonHeaders.verify(request.headers)
        buffer = bytearray()
        async for chunk in request.stream():
            if len(buffer) + len(chunk) > cls._MAX_BYTES:
                raise ContactError(413, "payload-too-large", "Payload too large")
            buffer.extend(chunk)
        return cls(bytes(buffer), request.receive)

    async def replay(self) -> Message:
        if self._body_bytes is None:
            return await self._receive()
        body, self._body_bytes = self._body_bytes, None
        return {"type": "http.request", "body": body, "more_body": False}
