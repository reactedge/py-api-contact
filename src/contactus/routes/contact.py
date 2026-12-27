from fastapi import APIRouter

from contactus.access.request_limits import Traffic
from contactus.controller.contact_handler import send_message

PATH = "/send/message"
router = APIRouter()
router.add_api_route(PATH, send_message, methods=["POST"], name="contact.submit")


def traffic(prefix: str, limit: int) -> Traffic:
    return Traffic(prefix + PATH, limit)
