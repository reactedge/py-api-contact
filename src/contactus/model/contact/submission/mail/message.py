from contactus.config import Delivery

from ..enquiry import Enquiry


class BrevoMessage:
    @staticmethod
    def build(enquiry: Enquiry, delivery: Delivery) -> dict[str, object]:
        email_body = enquiry.message
        if enquiry.additional_fields:
            field_lines = (f"{label}: {value}" for label, value in enquiry.additional_fields)
            email_body += "\n\n" + "\n".join(field_lines)
        return {
            "templateId": delivery.template_id,
            "sender": {"email": delivery.sender},
            "to": [{"email": delivery.recipient}],
            "replyTo": {"email": enquiry.email},
            "params": {
                "origin": enquiry.origin,
                "category": enquiry.category,
                "name": enquiry.name,
                "email": enquiry.email,
                "message": email_body,
            },
        }
