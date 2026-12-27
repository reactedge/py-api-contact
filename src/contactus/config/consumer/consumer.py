from typing import Self

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from .categories import Categories
from .credentials import Credentials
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
        Categories.verify(self.categories, self.category_recipients)
        Delivery.verify(self.sender, self.recipient, self.category_recipients)
        Credentials.verify(self.turnstile_secret, self.brevo_api_key)
        return self
