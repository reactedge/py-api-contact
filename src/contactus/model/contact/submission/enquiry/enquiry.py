import re
from dataclasses import dataclass

from contactus.lib.errors import ContactError
from contactus.model.contact.contracts import EmailAddress

from .plain_text import PlainText


@dataclass(frozen=True, repr=False)
class Enquiry:
    origin: str
    category: str
    name: str
    email: str
    message: str

    @classmethod
    def parse(cls, hostname: str, category: str, fields: dict[str, str]) -> "Enquiry":
        name = re.sub(
            r"[\x00-\x1f\x7f-\x9f]+", " ", PlainText.clean(fields.get("name", ""))
        ).strip()
        email = fields.get("email", "").strip()
        raw = PlainText.clean(fields.get("message", "")).replace("\r\n", "\n").replace("\r", "\n")
        message = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", raw).strip()
        if not all((name, email, message)):
            raise ContactError(400, "missing-fields", "Missing fields")
        if not EmailAddress.is_valid(email):
            raise ContactError(400, "invalid-email", "Invalid email address")
        if len(message.encode()) > 2000:
            raise ContactError(400, "message-too-long", "Message too long")
        return cls(hostname, category, name, email, message)
