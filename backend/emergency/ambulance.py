
import os
import re
import requests
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
AMBULANCE_PHONE_NUMBER = os.getenv("AMBULANCE_PHONE_NUMBER", "").strip()

AMBULANCE_TRIGGER = "LIFELINK_CALL_REQUEST"


def send_ambulance_call_request() -> dict:
    """
    Send the confirmed call request and configured phone number
    to Telegram so MacroDroid can open the dialler.

    This function never places a phone call itself.
    """

    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return {
            "success": False,
            "message": "Telegram bot token or chat ID is not configured.",
        }

    # Normalize and validate the configured phone number.
    phone_number = re.sub(r"[\s()-]", "", AMBULANCE_PHONE_NUMBER)

    if not re.fullmatch(r"\+?\d{7,15}", phone_number):
        return {
            "success": False,
            "message": (
                "AMBULANCE_PHONE_NUMBER is missing or invalid in .env."
            ),
        }

    url = (
        f"https://api.telegram.org/bot"
        f"{TELEGRAM_BOT_TOKEN}/sendMessage"
    )

    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": (
            f"{AMBULANCE_TRIGGER}\n"
            f"CALL_NUMBER: {phone_number}\n\n"
            "Lifelink AI: The call request was confirmed. "
            "Review the number and tap Call to proceed."
        ),
    }

    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        result = response.json()

        if not result.get("ok"):
            return {
                "success": False,
                "message": "Telegram rejected the message.",
            }

        return {
            "success": True,
            "message": (
                "Call request and phone number sent to Telegram. "
                "MacroDroid must open the dialler with that number."
            ),
        }

    except requests.RequestException as exc:
        print(f"Ambulance notification failed: {exc}")
        return {
            "success": False,
            "message": "Could not send the Telegram notification.",
        }
