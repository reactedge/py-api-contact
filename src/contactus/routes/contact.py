from fastapi import APIRouter

from contactus.controller.contact_handler import ContactHandler

PATH = "/send/message"
OPERATION = "contact.submit"
router = APIRouter()
router.add_api_route(PATH, ContactHandler.send_message, methods=["POST"], name=OPERATION)
