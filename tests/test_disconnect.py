import asyncio
import json

import httpx
from fastapi import FastAPI
from starlette.types import Message, Scope


class SubmissionClient:
    def __init__(self) -> None:
        self._request_messages: asyncio.Queue[Message] = asyncio.Queue()
        self._response_messages: list[Message] = []

    async def disconnect(self) -> None:
        await self._request_messages.put({"type": "http.disconnect"})

    async def receive(self, message: Message) -> None:
        self._response_messages.append(message)

    async def submit(self, app: FastAPI, body: bytes) -> int:
        scope: Scope = {
            "type": "http",
            "method": "POST",
            "scheme": "https",
            "path": "/contact/send/message",
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "state": {},
        }
        await self._request_messages.put({"type": "http.request", "body": body})
        async with app.router.lifespan_context(app):
            await app(scope, self._request_messages.get, self.receive)
        return self._response_messages[0]["status"]


def test_disconnect_during_delivery(settings, providers, payload) -> None:
    client = SubmissionClient()
    original_dispatch = providers.dispatch

    async def dispatch(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.brevo.com":
            await client.disconnect()
        return await original_dispatch(request)

    providers.dispatch = dispatch
    status = asyncio.run(client.submit(providers.app(settings), json.dumps(payload).encode()))
    assert status == 200
    assert len(providers.emails) == 1
    (span,) = providers.spans.get_finished_spans()
    assert span.events[-2].name == "contact.email.accepted"
    assert span.events[-1].attributes["contact.error.code"] == "client-disconnected"
