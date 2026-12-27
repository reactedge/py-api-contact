from typing import Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from contactus.model.contact.contracts import EmailAddress

from .delivery import Delivery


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
        self._check_categories()
        self._check_addresses()
        self._check_credentials()
        return self

    def _check_categories(self) -> None:
        if any(category != category.strip() for category in self.categories):
            raise ValueError("Categories must not contain surrounding whitespace")
        if not self.category_recipients.keys() <= self.categories:
            raise ValueError("Unknown recipient category")

    def _check_addresses(self) -> None:
        addresses = (self.sender, self.recipient, *self.category_recipients.values())
        if not all(EmailAddress.is_valid(address) for address in addresses):
            raise ValueError("Invalid delivery address")

    def _check_credentials(self) -> None:
        credentials = (self.turnstile_secret, self.brevo_api_key)
        if not all(secret.get_secret_value().strip() for secret in credentials):
            raise ValueError("Missing provider credentials")
