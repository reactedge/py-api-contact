import asyncio

import httpx

from contactus.config import Delivery
from contactus.lib.errors import ContactError
from contactus.observability.events import ContactEvent
from contactus.observability.route_trace import RouteTrace

from ..enquiry import Enquiry
from .message import BrevoMessage
from .outcome import DeliveryOutcome


class EnquirySender:
    def __init__(self, client: httpx.AsyncClient, endpoint: str) -> None:
        self._endpoint = endpoint
        self._client = client

    async def send(self, enquiry: Enquiry, delivery: Delivery) -> None:
        ContactEvent.record("email.requested")
        status = None
        try:
            with RouteTrace.provider("contact.provider") as provider:
                status = await self._submit(enquiry, delivery)
                provider.set_attribute("http.response.status_code", status)
                DeliveryOutcome.verify(status)
        except ContactError as exc:
            ContactEvent.record("email.failed", exc.reason, status)
            raise
        ContactEvent.record("email.accepted", status=status)

    async def _submit(self, enquiry: Enquiry, delivery: Delivery) -> int:
        try:
            async with asyncio.timeout(10):
                response = await self._client.post(
                    self._endpoint,
                    json=BrevoMessage.build(enquiry, delivery),
                    headers={"api-key": delivery.api_key.get_secret_value()},
                )
        except (TimeoutError, httpx.TimeoutException):
            raise DeliveryOutcome.uncertain(timeout=True) from None
        except httpx.HTTPError:
            raise DeliveryOutcome.uncertain(timeout=False) from None
        return response.status_code
