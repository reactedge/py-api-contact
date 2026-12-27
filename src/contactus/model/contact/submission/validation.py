from collections.abc import Mapping

from contactus.config import Consumer
from contactus.lib.errors import ContactError

from ..contracts import ContactRequest
from .enquiry import Enquiry


class SubmissionValidator:
    def __init__(self, consumers: Mapping[str, Consumer]) -> None:
        self._consumers = consumers

    def validate(self, body: ContactRequest, origin: str | None) -> tuple[Enquiry, str, Consumer]:
        token = body.token
        if not token or not token.strip():
            raise ContactError(400, "missing-cloudflare-token", "Missing Cloudflare token")
        hostname = body.origin.strip().lower()
        site = self._consumers.get(hostname)
        if site is None or (origin is not None and origin not in site.origins):
            raise ContactError(403, "forbidden-origin", "Forbidden")
        category = body.category.strip()
        if category not in site.categories:
            raise ContactError(400, "invalid-category", "Invalid category")
        enquiry = Enquiry.parse(hostname, category, body.fields)
        if len(token) > 2048:
            raise ContactError(400, "invalid-cloudflare-token", "Invalid Cloudflare token")
        return enquiry, token, site
