import json
from hashlib import sha256

from ..enquiry import Enquiry


class AttemptKey:
    """Preserve the Node service's field order and UTF-8 encoding across restarts."""

    @classmethod
    def enquiry(cls, enquiry: Enquiry) -> str:
        fields = (enquiry.origin, enquiry.category, enquiry.name, enquiry.email, enquiry.message)
        return cls.digest(json.dumps(fields, ensure_ascii=False, separators=(",", ":")))

    @staticmethod
    def digest(value: str) -> str:
        return sha256(value.encode()).hexdigest()
