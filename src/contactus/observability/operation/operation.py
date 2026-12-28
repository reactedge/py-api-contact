from uuid import uuid4

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from starlette.types import ASGIApp, Receive, Scope, Send

from ..events import ContactEvent
from .response import ObservedResponse


class RequestTracingMiddleware:
    def __init__(self, app: ASGIApp, provider: TracerProvider, submit: str) -> None:
        self._app = app
        self._tracer = provider.get_tracer("contactus")
        self._submit_path = submit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        operation_name = (
            "contact.submit"
            if scope["path"] == self._submit_path and scope["method"] == "POST"
            else "contact.http"
        )
        with self._tracer.start_as_current_span(
            operation_name,
            kind=trace.SpanKind.SERVER,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            span.set_attribute("http.request.method", scope["method"])
            span.set_attribute("correlation.id", str(uuid4()))
            ContactEvent.record("api.received")
            response = ObservedResponse(send)
            try:
                await self._app(scope, receive, response.send)
            finally:
                response.finish(span, disconnected=scope.get("contact.disconnected", False))


# Preserve the original import for existing callers.
Observation = RequestTracingMiddleware
