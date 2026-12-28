import asyncio

import httpx

from contactus.config import Delivery
from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent

from ..enquiry import Enquiry
from .message import BrevoMessage
from .outcome import DeliveryOutcome


class EnquirySender:
    def __init__(self, client: httpx.AsyncClient, endpoint: str) -> None:
        self._endpoint = endpoint
        self._client = client

    async def send(self, enquiry: Enquiry, delivery: Delivery) -> None:
        ContactEvent.record("email.requested")
        provider_status = None
        try:
            provider_status = await self._submit(enquiry, delivery)
            DeliveryOutcome.verify(provider_status)
        except ContactError as exc:
            ContactEvent.record("email.failed", exc.reason, provider_status)
            raise
        ContactEvent.record("email.accepted", status=provider_status)

    async def _submit(self, enquiry: Enquiry, delivery: Delivery) -> int:
        try:
            async with asyncio.timeout(10):
                brevo_response = await self._client.post(
                    self._endpoint,
                    json=BrevoMessage.build(enquiry, delivery),
                    headers={"api-key": delivery.api_key.get_secret_value()},
                )
        except (TimeoutError, httpx.TimeoutException):
            raise DeliveryOutcome.uncertain(timeout=True) from None
        except httpx.HTTPError:
            raise DeliveryOutcome.uncertain(timeout=False) from None
        return brevo_response.status_code
