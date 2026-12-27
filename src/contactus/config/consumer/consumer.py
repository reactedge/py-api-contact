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
        if any(category != category.strip() for category in self.categories):
            raise ValueError("Categories must not contain surrounding whitespace")
        if not self.category_recipients.keys() <= self.categories:
            raise ValueError("Unknown recipient category")
        if not all(
            EmailAddress.is_valid(x)
            for x in (self.sender, self.recipient, *self.category_recipients.values())
        ):
            raise ValueError("Invalid delivery address")
        if not all(
            s.get_secret_value().strip() for s in (self.turnstile_secret, self.brevo_api_key)
        ):
            raise ValueError("Missing provider credentials")
        return self
