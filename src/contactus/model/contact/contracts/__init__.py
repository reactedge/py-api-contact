from .contact_request import ContactRequest
from .email import EmailAddress
from .success import Success

valid_email = EmailAddress.is_valid

__all__ = ["ContactRequest", "EmailAddress", "Success", "valid_email"]
