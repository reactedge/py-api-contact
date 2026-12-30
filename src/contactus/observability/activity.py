from collections.abc import Iterator
from contextlib import contextmanager

from opentelemetry import trace

from .operation import Operation


class OpenTelemetryObserver:
    def __init__(self, tracer: trace.Tracer) -> None:
        self._tracer = tracer

    @contextmanager
    def start_operation(self, name: str) -> Iterator[Operation]:
        with self._tracer.start_as_current_span(
            name, kind=trace.SpanKind.SERVER, record_exception=False, set_status_on_exception=False
        ) as span:
            yield Operation(span)

    @contextmanager
    def start_child_operation(
        self, parent: Operation, name: str, *, kind: trace.SpanKind = trace.SpanKind.INTERNAL
    ) -> Iterator[Operation]:
        with self._tracer.start_as_current_span(
            name,
            context=trace.set_span_in_context(parent.span),
            kind=kind,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            yield Operation(span)
