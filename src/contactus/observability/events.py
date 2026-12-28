from dataclasses import dataclass

from opentelemetry import trace


@dataclass(frozen=True)
class ContactEvent:
    stage: str
    reason: str = ""
    provider_status: int | None = None

    def observe(self) -> None:
        span = trace.get_current_span()
        attributes: dict[str, str | int] = {"event.version": "1.0"}
        if self.reason:
            attributes["contact.error.code"] = self.reason
            span.set_attribute("contact.error.code", self.reason)
        if self.provider_status is not None:
            attributes["contact.email.provider.http.status_code"] = self.provider_status
        span.add_event("contact." + self.stage, attributes)

    @classmethod
    def record(cls, stage: str, reason: str = "", status: int | None = None) -> None:
        cls(stage, reason, status).observe()
