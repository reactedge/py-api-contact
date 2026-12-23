from pathlib import Path
from typing import Self
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from contactus.model.contact.contracts import valid_email

# Same category policy as the Trade Club Node contact service.
CATEGORIES = frozenset(
    {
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
)


def split_list(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)
    host: str = "127.0.0.1"
    submissions_per_minute: int = Field(default=30, gt=0)
    port: int = Field(default=8001, gt=0, le=65535)
    frontend_url: str = "http://localhost:3000"
    service_prefix: str = Field(default="", pattern=r"^(/[A-Za-z0-9_-]+)*$")
    contact_allowed_origins: str = "tradehome.club"
    cloudflare_turnstile_secret: SecretStr
    brevo_endpoint: str = Field(
        default="https://api.brevo.com/v3/smtp/email",
        validation_alias=AliasChoices("brevo_endpoint", "brevo_endoint"),
    )
    brevo_api_key: SecretStr
    contact_sender_email: str
    admin_email: str
    contact_category_recipients: dict[str, str] = Field(default_factory=dict)
    contact_submissions_db: Path = Path("contact-submissions.sqlite")
    otel_endpoint: str | None = None
    otel_service_name: str = "reactedge-contact"
    otel_version: str = "0.1.0"

    @property
    def origins(self) -> list[str]:
        return split_list(self.frontend_url)

    def allows(self, hostname: str, origin: str | None) -> bool:
        if hostname not in split_list(self.contact_allowed_origins):
            return False
        return origin is None or (origin in self.origins and urlsplit(origin).hostname == hostname)

    @model_validator(mode="after")
    def check_delivery(self) -> Self:
        if not self.contact_category_recipients.keys() <= CATEGORIES:
            raise ValueError("Unknown recipient category")
        addresses = (
            self.contact_sender_email,
            self.admin_email,
            *self.contact_category_recipients.values(),
        )
        if not all(valid_email(address) for address in addresses):
            raise ValueError("Invalid delivery address")
        if not all(
            secret.get_secret_value().strip()
            for secret in (self.cloudflare_turnstile_secret, self.brevo_api_key)
        ):
            raise ValueError("Missing provider credentials")
        if str(self.contact_submissions_db) == ":memory:":
            raise ValueError("Duplicate protection requires persistent storage")
        return self

    @model_validator(mode="after")
    def check_origins(self) -> Self:
        for origin in self.origins:
            url = urlsplit(origin)
            if (
                url.scheme not in {"https", "http"}
                or not url.hostname
                or url.username is not None
                or origin != f"{url.scheme}://{url.netloc}"
            ):
                raise ValueError("FRONTEND_URL must contain exact browser origins")
            _ = url.port
        return self
