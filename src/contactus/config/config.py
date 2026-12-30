from pathlib import Path
from typing import Annotated

from pydantic import AliasChoices, BeforeValidator, Field, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from .consumer import Consumer
from .consumer_map import ConsumerMap
from .site import Site


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    consumers: Annotated[dict[str, Consumer], NoDecode, BeforeValidator(ConsumerMap.parse)] = Field(
        min_length=1
    )
    host: str = "127.0.0.1"
    submissions_per_minute: int = Field(default=30, gt=0)
    journey_events_per_minute: int = Field(default=120, gt=0)
    port: int = Field(default=8001, gt=0, le=65535)
    service_prefix: str = Field(default="", pattern=r"^(/[A-Za-z0-9_-]+)*$")
    brevo_endpoint: str = Field(
        default="https://api.brevo.com/v3/smtp/email",
        validation_alias=AliasChoices("brevo_endpoint", "brevo_endoint"),
    )
    contact_submissions_db: Path = Path("contact-submissions.sqlite")
    otel_endpoint: str | None = None
    otel_service_name: str = "reactedge-contact"
    otel_version: str = "0.1.0"

    @property
    def origins(self) -> list[str]:
        return [origin for site in self.consumers.values() for origin in site.origins]

    @field_validator("consumers")
    @classmethod
    def verify_sites(cls, consumers: dict[str, Consumer]) -> dict[str, Consumer]:
        for host, consumer in consumers.items():
            Site.verify(host, consumer.origins)
        return consumers

    @field_validator("contact_submissions_db")
    @classmethod
    def require_persistent_storage(cls, path: Path) -> Path:
        if str(path) == ":memory:":
            raise ValueError("Duplicate protection requires persistent storage")
        return path
