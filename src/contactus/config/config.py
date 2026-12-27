import json
import re
from pathlib import Path
from typing import Annotated, Self
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from .consumer import Consumer


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    consumers: Annotated[dict[str, Consumer], NoDecode] = Field(min_length=1)
    host: str = "127.0.0.1"
    submissions_per_minute: int = Field(default=30, gt=0)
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

    @field_validator("consumers", mode="before")
    @classmethod
    def parse_consumers(cls, value: object) -> object:
        # Decode after source selection so an environment override replaces the entire map.
        if isinstance(value, str):
            return json.loads(value, object_pairs_hook=cls._unique_keys)
        return value

    @property
    def origins(self) -> list[str]:
        return [origin for site in self.consumers.values() for origin in site.origins]

    @model_validator(mode="after")
    def check_sites(self) -> Self:
        for host, site in self.consumers.items():
            self._check_hostname(host, site.origins)
        if str(self.contact_submissions_db) == ":memory:":
            raise ValueError("Duplicate protection requires persistent storage")
        return self

    @staticmethod
    def _unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate key in CONSUMERS")
        return result

    @staticmethod
    def _check_hostname(host: str, origins: list[str]) -> None:
        label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        if len(host) > 253 or not all(re.fullmatch(label, part) for part in host.split(".")):
            raise ValueError("CONSUMERS keys must be lowercase hostnames")
        for origin in origins:
            url = urlsplit(origin)
            port = f":{url.port}" if url.port is not None else ""
            if url.scheme not in {"https", "http"} or origin != f"{url.scheme}://{host}{port}":
                raise ValueError("Each browser origin must match its configured hostname")
