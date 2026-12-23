from pathlib import Path
from typing import Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from contactus.model.contact.contracts import valid_email


class Consumer(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    origins: list[str] = Field(min_length=1)
    categories: set[str] = Field(min_length=1)
    turnstile_secret: SecretStr
    brevo_api_key: SecretStr
    sender: str
    recipient: str
    category_recipients: dict[str, str] = Field(default_factory=dict)
    template_id: int = Field(default=1, gt=0)

    @model_validator(mode="after")
    def check_delivery(self) -> Self:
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


def split_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    consumers: dict[str, Consumer] = Field(
        default_factory=dict, min_length=1, validate_default=False
    )
    frontend_url: str = "http://localhost:3000"
    contact_allowed_origins: str = ""
    cloudflare_turnstile_secret: SecretStr = SecretStr("")
    brevo_api_key: SecretStr = SecretStr("")
    contact_sender_email: str = ""
    admin_email: str = ""
    contact_category_recipients: dict[str, str] = Field(default_factory=dict)
    contact_categories: set[str] = {
        "",
        "one-to-one",
        "group",
        "availability",
        "general",
        "listing",
        "correction",
        "privacy",
        "tutor-online",
        "tutor-in-person",
        "tutor-both",
        "tutor-unsure",
    }
    otel_host: str | None = None
    contact_submissions_db: Path = Path("contact-submissions.sqlite")
    service_prefix: str = Field(default="", pattern=r"^(/[A-Za-z0-9_-]+)*$")
    port: int = Field(default=8001, gt=0, le=65535)
    host: str = "127.0.0.1"
    submissions_per_minute: int = Field(default=30, gt=0)
    otel_endpoint: str | None = None
    otel_service_name: str = "reactedge-contact"
    otel_version: str = "0.1.0"

    def _flat_consumers(self) -> dict[str, Consumer]:
        hosts = split_list(self.contact_allowed_origins.lower())
        if not hosts:
            raise ValueError("Set CONTACT_ALLOWED_ORIGINS or CONSUMERS")
        grouped: dict[str, list[str]] = {host: [] for host in hosts}
        for origin in split_list(self.frontend_url):
            hostname = urlsplit(origin).hostname
            if not hostname or hostname not in grouped:
                raise ValueError("FRONTEND_URL must use a CONTACT_ALLOWED_ORIGINS hostname")
            grouped[hostname].append(origin)
        if not all(grouped.values()):
            raise ValueError("Include a FRONTEND_URL for every allowed hostname")
        return {
            host: Consumer(
                origins=origins,
                categories=self.contact_categories,
                turnstile_secret=self.cloudflare_turnstile_secret,
                brevo_api_key=self.brevo_api_key,
                sender=self.contact_sender_email,
                recipient=self.admin_email,
                category_recipients=self.contact_category_recipients,
            )
            for host, origins in grouped.items()
        }

    @model_validator(mode="after")
    def check_sites(self) -> Self:
        if not self.consumers:
            self.consumers = self._flat_consumers()
        for host, site in self.consumers.items():
            for origin in site.origins:
                url = urlsplit(origin)
                if (
                    url.scheme not in {"https", "http"}
                    or url.hostname != host
                    or url.username is not None
                    or origin != f"{url.scheme}://{url.netloc}"
                ):
                    raise ValueError("Each browser origin must match its configured hostname")
                _ = url.port
        if str(self.contact_submissions_db) == ":memory:":
            raise ValueError("Duplicate protection requires persistent storage")
        return self
