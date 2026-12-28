from contactus.config import Delivery

from ..enquiry import Enquiry


class BrevoMessage:
    @staticmethod
    def build(enquiry: Enquiry, delivery: Delivery) -> dict[str, object]:
        message = enquiry.message
        if enquiry.additional_fields:
            lines = (f"{key}: {value}" for key, value in enquiry.additional_fields)
            message += "\n\n" + "\n".join(lines)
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
                "message": message,
            },
        }
