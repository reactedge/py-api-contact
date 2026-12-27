from dataclasses import dataclass

from pydantic import SecretStr


@dataclass(frozen=True, repr=False)
class Delivery:
    sender: str
    recipient: str
    template_id: int
    api_key: SecretStr
