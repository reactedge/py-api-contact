from typing import Self

from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.types import Message, Receive

from contactus.lib.errors import ContactError


class JsonBody:
    """Buffer one bounded request and forward subsequent disconnect messages."""

    _MAX_BYTES = 32 * 1024

    def __init__(self, data: bytes, receive: Receive) -> None:
        self._data: bytes | None = data
        self._receive = receive

    @classmethod
    async def read(cls, request: Request) -> Self:
        cls._check_headers(request.headers)
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > cls._MAX_BYTES:
                raise ContactError(413, "payload-too-large", "Payload too large")
            data.extend(chunk)
        return cls(bytes(data), request.receive)

    @staticmethod
    def _check_headers(headers: Headers) -> None:
        if headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise ContactError(415, "unsupported-media-type", "Expected application/json")
        if headers.get("content-encoding", "identity").lower() != "identity":
            raise ContactError(415, "unsupported-encoding", "Unsupported request encoding")

    async def replay(self) -> Message:
        if self._data is None:
            return await self._receive()
        data, self._data = self._data, None
        return {"type": "http.request", "body": data, "more_body": False}
