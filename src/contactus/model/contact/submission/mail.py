import asyncio
from dataclasses import asdict

import httpx

from contactus.config import Delivery
from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent

from .enquiry import Enquiry


class EnquirySender:
    def __init__(self, client: httpx.AsyncClient, endpoint: str) -> None:
        self._endpoint = endpoint
        self._client = client

    async def send(self, enquiry: Enquiry, delivery: Delivery) -> None:
        ContactEvent.record("email.requested")
        status = None
        try:
            status = await self._submit(enquiry, delivery)
            if status >= 500:
                raise self._uncertain(status == 504)
            if status != 201:
                raise ContactError(502, "send-failed", "Email provider did not confirm acceptance")
        except ContactError as exc:
            ContactEvent.record("email.failed", exc.reason, status)
            raise
        ContactEvent.record("email.accepted", status=status)

    async def _submit(self, enquiry: Enquiry, delivery: Delivery) -> int:
        try:
            async with asyncio.timeout(10):
                response = await self._client.post(
                    self._endpoint,
                    json=self._payload(enquiry, delivery),
                    headers={"api-key": delivery.api_key.get_secret_value()},
                )
        except (TimeoutError, httpx.TimeoutException):
            raise self._uncertain(True) from None
        except httpx.HTTPError:
            raise self._uncertain(False) from None
        return response.status_code

    @staticmethod
    def _uncertain(timeout: bool) -> ContactError:
        return ContactError(
            504 if timeout else 502,
            "send-outcome-unknown",
            "Email submission could not be confirmed",
        )

    @staticmethod
    def _payload(enquiry: Enquiry, delivery: Delivery) -> dict[str, object]:
        return {
            "templateId": delivery.template_id,
            "sender": {"email": delivery.sender},
            "to": [{"email": delivery.recipient}],
            "replyTo": {"email": enquiry.email},
            "params": asdict(enquiry),
        }
