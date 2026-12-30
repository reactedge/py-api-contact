import asyncio
import json

import httpx
from fastapi import FastAPI
from starlette.types import Message, Scope


class SubmissionClient:
    def __init__(self) -> None:
        self._messages: asyncio.Queue[Message] = asyncio.Queue()
        self._responses: list[Message] = []

    async def disconnect(self) -> None:
        await self._messages.put({"type": "http.disconnect"})

    async def receive(self, message: Message) -> None:
        self._responses.append(message)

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
        await self._messages.put({"type": "http.request", "body": body})
        async with app.router.lifespan_context(app):
            await app(scope, self._messages.get, self.receive)
        return self._responses[0]["status"]


def test_disconnect_during_delivery(settings, providers, payload) -> None:
    client = SubmissionClient()
    original = providers.dispatch

    async def dispatch(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.brevo.com":
            await client.disconnect()
        return await original(request)

    providers.dispatch = dispatch
    status = asyncio.run(client.submit(providers.app(settings), json.dumps(payload).encode()))
    assert status == 200
    assert len(providers.emails) == 1
    provider, span, request = providers.spans.get_finished_spans()
    assert provider.name == "contact.provider" and provider.status.is_ok
    assert span.name == "contact.submit" and request.name == "contact.request"
    assert not span.status.is_ok and not request.status.is_ok
    assert request.attributes["error.type"] == "client_disconnected"
    assert span.events[-2].name == "contact.email.accepted"
    assert span.events[-1].attributes["contact.error.code"] == "client-disconnected"
