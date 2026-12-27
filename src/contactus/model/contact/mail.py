import asyncio
from dataclasses import asdict

import httpx

from contactus.config import Consumer
from contactus.lib.errors import ContactError
from contactus.observability.events import event

from .enquiry import Enquiry


def uncertain(timeout: bool) -> ContactError:
    return ContactError(
        504 if timeout else 502, "send-outcome-unknown", "Email submission could not be confirmed"
    )


class EnquirySender:
    def __init__(self, client: httpx.AsyncClient):
        self._client = client

    async def send(self, enquiry: Enquiry, site: Consumer, endpoint: str) -> None:
        event("email.requested")
        status = None
        try:
            status = await self._submit(enquiry, site, endpoint)
            if status >= 500:
                raise uncertain(status == 504)
            if status != 201:
                raise ContactError(502, "send-failed", "Email provider did not confirm acceptance")
        except ContactError as exc:
            event("email.failed", exc.reason, status)
            raise
        event("email.accepted", status=status)

    async def _submit(self, enquiry: Enquiry, site: Consumer, endpoint: str) -> int:
        recipient = site.category_recipients.get(enquiry.category, site.recipient)
        payload = {
            "templateId": site.template_id,
            "sender": {"email": site.sender},
            "to": [{"email": recipient}],
            "replyTo": {"email": enquiry.email},
            "params": asdict(enquiry),
        }
        try:
            async with asyncio.timeout(10):
                response = await self._client.post(
                    endpoint,
                    json=payload,
                    headers={"api-key": site.brevo_api_key.get_secret_value()},
                )
        except (TimeoutError, httpx.TimeoutException):
            raise uncertain(True) from None
        except httpx.HTTPError:
            raise uncertain(False) from None
        return response.status_code
