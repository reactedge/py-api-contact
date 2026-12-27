from dataclasses import asdict

from contactus.config import Delivery

from ..enquiry import Enquiry


class BrevoMessage:
    @staticmethod
    def build(enquiry: Enquiry, delivery: Delivery) -> dict[str, object]:
        return {
            "templateId": delivery.template_id,
            "sender": {"email": delivery.sender},
            "to": [{"email": delivery.recipient}],
            "replyTo": {"email": enquiry.email},
            "params": asdict(enquiry),
        }
