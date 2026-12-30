from dataclasses import dataclass

from opentelemetry import trace
from opentelemetry.util.types import Attributes, AttributeValue


@dataclass(frozen=True)
class Operation:
    """The observer owns the span lifetime. Never attach raw exceptions to spans."""

    span: trace.Span

    def set_attribute(self, key: str, value: AttributeValue) -> None:
        self.span.set_attribute(key, value)

    def add_event(self, name: str, attributes: Attributes = None) -> None:
        self.span.add_event(name, attributes)

    def complete(self, status_code: int, *, disconnected: bool = False) -> None:
        self.span.set_attribute("http.response.status_code", status_code)
        if disconnected:
            self.fail("client_disconnected")
        elif status_code >= 400:
            self.fail(str(status_code))
        else:
            self.succeed()

    def succeed(self) -> None:
        self.span.set_status(trace.StatusCode.OK)

    def fail(self, error_type: str) -> None:
        self.span.set_attribute("error.type", error_type)
        self.span.set_status(trace.StatusCode.ERROR)
