from asyncio import CancelledError
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import ClassVar

from opentelemetry.trace import INVALID_SPAN, SpanKind

from .activity import OpenTelemetryObserver
from .operation import Operation


@dataclass
class RouteTrace:
    telemetry: OpenTelemetryObserver
    request: Operation
    route: Operation
    correlation_id: str | None = None

    _active: ClassVar[ContextVar["RouteTrace"]] = ContextVar("route_trace")

    @contextmanager
    def activate(self) -> Iterator[None]:
        token = self._active.set(self)
        try:
            yield
        finally:
            self._active.reset(token)

    @classmethod
    def current(cls) -> "RouteTrace":
        return cls._active.get()

    def correlate(self, correlation_id: str) -> None:
        self.correlation_id = correlation_id
        self.request.set_attribute("correlation.id", correlation_id)
        self.route.set_attribute("correlation.id", correlation_id)

    @classmethod
    @contextmanager
    def provider(cls, name: str) -> Iterator[Operation]:
        trace = cls._active.get(None)
        if trace is None:
            # Delivery can also run outside the HTTP request lifecycle.
            yield Operation(INVALID_SPAN)
            return
        with trace.telemetry.start_child_operation(
            trace.route, name, kind=SpanKind.CLIENT
        ) as provider:
            if trace.correlation_id:
                provider.set_attribute("correlation.id", trace.correlation_id)
            try:
                yield provider
            except CancelledError:
                provider.fail("cancelled")
                raise
            except Exception:
                provider.fail("provider_error")
                raise
            provider.succeed()
