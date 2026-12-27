from uuid import uuid4

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .events import ContactEvent


class Observation:
    def __init__(self, app: ASGIApp, provider: TracerProvider, submit: str) -> None:
        self._app = app
        self._tracer = provider.get_tracer("contactus")
        self._submit = submit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        operation = (
            "contact.submit"
            if scope["path"] == self._submit and scope["method"] == "POST"
            else "contact.http"
        )
        with self._tracer.start_as_current_span(
            operation,
            kind=trace.SpanKind.SERVER,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            span.set_attribute("http.request.method", scope["method"])
            span.set_attribute("correlation.id", str(uuid4()))
            ContactEvent.record("api.received")
            await self._process(scope, receive, send, span)

    async def _process(self, scope: Scope, receive: Receive, send: Send, span: trace.Span) -> None:
        status = 500

        async def respond(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["Cache-Control"] = "no-store"
            await send(message)

        try:
            await self._app(scope, receive, respond)
        finally:
            disconnected = scope.get("contact.disconnected", False)
            ok = status < 400 and not disconnected
            span.set_attribute("http.response.status_code", status)
            span.set_status(trace.StatusCode.OK if ok else trace.StatusCode.ERROR)
            ContactEvent.record(
                "api.succeeded" if ok else "api.failed",
                "client-disconnected" if disconnected else "",
            )
