from fastapi import APIRouter

from contactus.controller.journey_event import JourneyEvent

PATH = "/events/contact"
router = APIRouter()
router.add_api_route(
    PATH, JourneyEvent.record, methods=["POST"], name="contact.journey", status_code=204
)
