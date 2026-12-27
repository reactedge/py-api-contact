from fastapi import APIRouter

from contactus.controller.contact_handler import ContactHandler

PATH = "/send/message"
router = APIRouter()
router.add_api_route(PATH, ContactHandler.send_message, methods=["POST"], name="contact.submit")
