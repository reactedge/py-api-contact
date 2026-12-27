from dataclasses import dataclass

from pydantic import SecretStr

from contactus.model.contact.contracts import EmailAddress


@dataclass(frozen=True, repr=False)
class Delivery:
    sender: str
    recipient: str
    template_id: int
    api_key: SecretStr

    @staticmethod
    def verify(sender: str, recipient: str, overrides: dict[str, str]) -> None:
        addresses = (sender, recipient, *overrides.values())
        if not all(EmailAddress.is_valid(address) for address in addresses):
            raise ValueError("Invalid delivery address")
