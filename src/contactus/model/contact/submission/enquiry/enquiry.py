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
    additional_fields: tuple[tuple[str, str], ...] = ()

    @classmethod
    def parse(cls, hostname: str, category: str, fields: dict[str, str]) -> "Enquiry":
        name = PlainText.single_line(fields.get("name", ""))
        email = fields.get("email", "").strip()
        message = PlainText.multiline(fields.get("message", ""))
        if not all((name, email, message)):
            raise ContactError(400, "missing-fields", "Missing fields")
        if not EmailAddress.is_valid(email):
            raise ContactError(400, "invalid-email", "Invalid email address")
        if len(message.encode()) > 2000:
            raise ContactError(400, "message-too-long", "Message too long")
        return cls(hostname, category, name, email, message, cls._additional_fields(fields))

    @staticmethod
    def _additional_fields(fields: dict[str, str]) -> tuple[tuple[str, str], ...]:
        additional = []
        for key, value in fields.items():
            if key in {"name", "email", "message"}:
                continue
            label = PlainText.single_line(key)
            if label:
                additional.append((label, PlainText.single_line(value)))
        return tuple(additional)
