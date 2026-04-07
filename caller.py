"""
caller.py — Reads contacts.csv and dials each number via Twilio.

Usage:
    python caller.py

Environment variables (set in .env):
    TWILIO_ACCOUNT_SID  — Your Twilio Account SID
    TWILIO_AUTH_TOKEN   — Your Twilio Auth Token
    TWILIO_FROM_NUMBER  — Your Twilio phone number (e.g. +15551234567)
    WEBHOOK_BASE_URL    — Publicly reachable base URL for your Flask server
                          (e.g. https://your-ngrok-url.ngrok.io)
"""

import csv
import os
import sys
import time
from urllib.parse import urlencode

from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID")
AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN")
FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER")
WEBHOOK_BASE_URL = os.getenv("WEBHOOK_BASE_URL", "").rstrip("/")
CONTACTS_FILE = os.path.join(os.path.dirname(__file__), "contacts.csv")

# Delay between calls in seconds (be respectful of rate limits).
CALL_DELAY_SECONDS = int(os.getenv("CALL_DELAY_SECONDS", "5"))


def _validate_env() -> None:
    missing = [
        var
        for var in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER", "WEBHOOK_BASE_URL")
        if not os.getenv(var)
    ]
    if missing:
        print(f"ERROR: Missing required environment variables: {', '.join(missing)}")
        print("Copy .env.example to .env and fill in your credentials.")
        sys.exit(1)


def _load_contacts(path: str) -> list[dict]:
    contacts = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row.get("name", "").strip()
            phone = row.get("phone", "").strip()
            if name and phone:
                contacts.append({"name": name, "phone": phone})
    return contacts


def _build_answer_url(name: str, phone: str) -> str:
    """Build the /answer webhook URL with contact info as query params."""
    params = urlencode({"name": name, "phone": phone})
    return f"{WEBHOOK_BASE_URL}/answer?{params}"


def _build_result_url(name: str, phone: str) -> str:
    params = urlencode({"name": name, "phone": phone})
    return f"{WEBHOOK_BASE_URL}/result?{params}"


def dial_all(contacts: list[dict]) -> None:
    client = Client(ACCOUNT_SID, AUTH_TOKEN)
    total = len(contacts)

    for idx, contact in enumerate(contacts, start=1):
        name = contact["name"]
        phone = contact["phone"]
        print(f"[{idx}/{total}] Calling {name} at {phone} …")

        try:
            call = client.calls.create(
                to=phone,
                from_=FROM_NUMBER,
                url=_build_answer_url(name, phone),
                method="POST",
                status_callback=_build_result_url(name, phone),
                status_callback_method="POST",
            )
            print(f"  → Call SID: {call.sid}")
        except Exception as exc:
            print(f"  ERROR: Could not call {phone}: {exc}")

        if idx < total:
            time.sleep(CALL_DELAY_SECONDS)

    print("\nAll calls initiated. Check results.csv for outcomes.")


def main() -> None:
    _validate_env()
    contacts = _load_contacts(CONTACTS_FILE)
    if not contacts:
        print(f"No contacts found in {CONTACTS_FILE}. Add rows and try again.")
        sys.exit(1)
    print(f"Loaded {len(contacts)} contact(s) from {CONTACTS_FILE}.")
    dial_all(contacts)


if __name__ == "__main__":
    main()
