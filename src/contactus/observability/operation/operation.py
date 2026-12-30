from uuid import uuid4

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

from ..events import ContactEvent
from ..journey import Journey
from .response import ObservedResponse


class Observation:
    def __init__(self, app: ASGIApp, provider: TracerProvider, operations: dict[str, str]) -> None:
        self._app = app
        self._tracer = provider.get_tracer("contactus")
        self._operations = operations

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        operation = "contact.http"
        if scope["method"] == "POST":
            operation = self._operations.get(scope["path"], operation)
        with self._tracer.start_as_current_span(
            operation,
            kind=trace.SpanKind.SERVER,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            span.set_attribute("http.request.method", scope["method"])
            span.set_attribute("correlation.id", str(uuid4()))
            ContactEvent.record("api.received")
            if operation == "contact.submit":
                Journey.received(Request(scope))
            response = ObservedResponse(send)
            try:
                await self._app(scope, receive, response.send)
            finally:
                response.finish(span, disconnected=scope.get("contact.disconnected", False))
