import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Self
from urllib.parse import urlsplit

from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from contactus.model.contact.contracts import valid_email


@dataclass(frozen=True, repr=False)
class Delivery:
    sender: str
    recipient: str
    template_id: int
    api_key: SecretStr


class Consumer(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    origins: list[str] = Field(min_length=1)
    categories: set[str] = Field(min_length=1)
    turnstile_secret: SecretStr
    brevo_api_key: SecretStr
    sender: str
    recipient: str
    category_recipients: dict[str, str] = Field(default_factory=dict)
    template_id: int = Field(default=1, gt=0, strict=True)

    def delivery_for(self, category: str) -> Delivery:
        return Delivery(
            sender=self.sender,
            recipient=self.category_recipients.get(category, self.recipient),
            template_id=self.template_id,
            api_key=self.brevo_api_key,
        )

    @model_validator(mode="after")
    def check_delivery(self) -> Self:
        if any(category != category.strip() for category in self.categories):
            raise ValueError("Categories must not contain surrounding whitespace")
        if not self.category_recipients.keys() <= self.categories:
            raise ValueError("Unknown recipient category")
        if not all(
            valid_email(x)
            for x in (self.sender, self.recipient, *self.category_recipients.values())
        ):
            raise ValueError("Invalid delivery address")
        if not all(
            s.get_secret_value().strip() for s in (self.turnstile_secret, self.brevo_api_key)
        ):
            raise ValueError("Missing provider credentials")
        return self


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate key in CONSUMERS")
    return result


def check_hostname(host: str, origins: list[str]) -> None:
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if len(host) > 253 or not all(re.fullmatch(label, part) for part in host.split(".")):
        raise ValueError("CONSUMERS keys must be lowercase hostnames")
    for origin in origins:
        url = urlsplit(origin)
        port = f":{url.port}" if url.port is not None else ""
        if url.scheme not in {"https", "http"} or origin != f"{url.scheme}://{host}{port}":
            raise ValueError("Each browser origin must match its configured hostname")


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
            return json.loads(value, object_pairs_hook=unique_keys)
        return value

    @property
    def origins(self) -> list[str]:
        return [origin for site in self.consumers.values() for origin in site.origins]

    @model_validator(mode="after")
    def check_sites(self) -> Self:
        for host, site in self.consumers.items():
            check_hostname(host, site.origins)
        if str(self.contact_submissions_db) == ":memory:":
            raise ValueError("Duplicate protection requires persistent storage")
        return self
