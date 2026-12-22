import re
from dataclasses import dataclass
from html.parser import HTMLParser

from contactus.config import Consumer
from contactus.lib.errors import ContactError

from .contracts import ContactRequest, valid_email


class PlainText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.parts: list[str] = []
        self.hidden = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self.hidden = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self.hidden = False

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)

    def handle_entityref(self, name: str) -> None:
        self.handle_data(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.handle_data(f"&#{name};")

    @classmethod
    def clean(cls, value: str) -> str:
        parser = cls()
        parser.feed(value)
        parser.close()
        return "".join(parser.parts)


@dataclass(frozen=True, repr=False)
class Enquiry:
    origin: str
    category: str
    name: str
    email: str
    message: str

    @classmethod
    def parse(cls, body: ContactRequest, site: Consumer) -> "Enquiry":
        category = body.category.strip()
        if category not in site.categories:
            raise ContactError(400, "invalid-category", "Invalid category")
        fields = body.fields
        name = re.sub(
            r"[\x00-\x1f\x7f-\x9f]+", " ", PlainText.clean(fields.get("name", ""))
        ).strip()
        email = fields.get("email", "").strip()
        raw = PlainText.clean(fields.get("message", "")).replace("\r\n", "\n").replace("\r", "\n")
        message = re.sub(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", "", raw).strip()
        if not all((name, email, message)):
            raise ContactError(400, "missing-fields", "Missing fields")
        if not valid_email(email):
            raise ContactError(400, "invalid-email", "Invalid email address")
        if len(message.encode()) > 2000:
            raise ContactError(400, "message-too-long", "Message too long")
        return cls(body.origin.strip().lower(), category, name, email, message)
