from fastapi import APIRouter

from contactus.controller.contact_handler import send_message

PATH = "/send/message"
router = APIRouter()
router.add_api_route(PATH, send_message, methods=["POST"], name="contact.submit")
