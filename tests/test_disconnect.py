import asyncio
import json


def test_disconnect_during_delivery(settings, providers, payload):
    async def simulate():
        app = providers.app(settings)
        path = "/contact/send/message"
        scope = {
            "type": "http",
            "method": "POST",
            "scheme": "https",
            "path": path,
            "query_string": b"",
            "headers": [(b"content-type", b"application/json")],
            "state": {},
        }
        await messages.put({"type": "http.request", "body": json.dumps(payload).encode()})
        received = []

        async def send(message):
            received.append(message)

        async with app.router.lifespan_context(app):
            await app(scope, messages.get, send)
        assert received[0]["status"] == 200

    original = providers.dispatch

    async def dispatch(request):
        if request.url.host == "api.brevo.com":
            await messages.put({"type": "http.disconnect"})
        return await original(request)

    messages = asyncio.Queue()
    providers.dispatch = dispatch
    asyncio.run(simulate())
    assert len(providers.emails) == 1
    (span,) = providers.spans.get_finished_spans()
    assert span.events[-2].name == "contact.email.accepted"
    assert span.events[-1].attributes["contact.error.code"] == "client-disconnected"
