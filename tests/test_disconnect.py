import asyncio
import json

import httpx
from fastapi import FastAPI
from starlette.types import Message, Scope


async def simulate_submission(app: FastAPI, messages: asyncio.Queue[Message], body: bytes) -> None:
    scope: Scope = {
        "type": "http",
        "method": "POST",
        "scheme": "https",
        "path": "/contact/send/message",
        "query_string": b"",
        "headers": [(b"content-type", b"application/json")],
        "state": {},
    }
    await messages.put({"type": "http.request", "body": body})
    received: list[Message] = []

    async def send(message: Message) -> None:
        received.append(message)

    async with app.router.lifespan_context(app):
        await app(scope, messages.get, send)
    assert received[0]["status"] == 200


def test_disconnect_during_delivery(settings, providers, payload) -> None:
    messages: asyncio.Queue[Message] = asyncio.Queue()
    original = providers.dispatch

    async def dispatch(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.brevo.com":
            await messages.put({"type": "http.disconnect"})
        return await original(request)

    providers.dispatch = dispatch
    asyncio.run(
        simulate_submission(providers.app(settings), messages, json.dumps(payload).encode())
    )
    assert len(providers.emails) == 1
    (span,) = providers.spans.get_finished_spans()
    assert span.events[-2].name == "contact.email.accepted"
    assert span.events[-1].attributes["contact.error.code"] == "client-disconnected"
