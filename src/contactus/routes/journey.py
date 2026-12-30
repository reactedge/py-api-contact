from fastapi import APIRouter

from contactus.controller.journey_handler import JourneyHandler

PATH = "/events/contact"
OPERATION = "contact.journey"
router = APIRouter()
router.add_api_route(PATH, JourneyHandler.record, methods=["POST"], name=OPERATION, status_code=204)
