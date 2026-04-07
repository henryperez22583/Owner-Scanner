"""
call_owners.py – Read numbers.csv and initiate outbound Twilio calls.

Usage:
    python call_owners.py [--input numbers.csv]

The script reads every row from the input CSV, places a call to each number,
and records the {call_sid: name} mapping in pending_calls.json so that
app.py can look up the owner's name when Twilio delivers the webhook.
"""

import argparse
import csv
import json
import os
import sys
import threading
import time

from dotenv import load_dotenv
from twilio.rest import Client

load_dotenv()

# ---------------------------------------------------------------------------
# Config from environment
# ---------------------------------------------------------------------------
ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER", "")
BASE_URL = os.getenv("BASE_URL", "").rstrip("/")

PENDING_FILE = os.getenv("PENDING_FILE", "pending_calls.json")

# Seconds to wait between consecutive calls (avoid overwhelming the API).
CALL_DELAY = float(os.getenv("CALL_DELAY", "2"))

_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _validate_env() -> None:
    """Abort early if required environment variables are missing."""
    missing = [
        v
        for v in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER", "BASE_URL")
        if not os.getenv(v)
    ]
    if missing:
        sys.exit(
            f"[ERROR] Missing required environment variables: {', '.join(missing)}\n"
            "Copy .env.example to .env and fill in the values."
        )


def _load_pending() -> dict:
    if not os.path.exists(PENDING_FILE):
        return {}
    with open(PENDING_FILE, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _save_pending(pending: dict) -> None:
    with open(PENDING_FILE, "w", encoding="utf-8") as fh:
        json.dump(pending, fh, indent=2)


def _read_numbers(input_file: str) -> list:
    """
    Return a list of dicts with keys 'name' and 'phone_number'.
    Skips rows that are missing either field.
    """
    rows = []
    with open(input_file, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            name = (row.get("name") or "").strip()
            phone = (row.get("phone_number") or "").strip()
            if name and phone:
                rows.append({"name": name, "phone_number": phone})
            else:
                print(f"[WARN] Skipping incomplete row: {row}")
    return rows


# ---------------------------------------------------------------------------
# Call logic
# ---------------------------------------------------------------------------

def _mask_phone(phone: str) -> str:
    """Return a masked phone number showing only the last 4 digits."""
    clean = phone.replace(" ", "")
    if len(clean) > 4:
        return "*" * (len(clean) - 4) + clean[-4:]
    return "*" * len(clean)


def place_calls(input_file: str) -> None:
    _validate_env()

    client = Client(ACCOUNT_SID, AUTH_TOKEN)
    owners = _read_numbers(input_file)

    if not owners:
        sys.exit(f"[ERROR] No valid entries found in '{input_file}'.")

    voice_url = f"{BASE_URL}/voice"
    print(f"Voice webhook URL: {voice_url}")
    print(f"Placing calls to {len(owners)} number(s) …\n")

    for entry in owners:
        name = entry["name"]
        phone = entry["phone_number"]
        try:
            call = client.calls.create(
                to=phone,
                from_=FROM_NUMBER,
                url=voice_url,
                method="POST",
            )
            print(f"[OK]   Called {name} ({_mask_phone(phone)}) → SID {call.sid}")

            # Record the mapping so the webhook can resolve the name.
            with _lock:
                pending = _load_pending()
                pending[call.sid] = {"name": name, "phone_number": phone}
                _save_pending(pending)

        except Exception as exc:  # noqa: BLE001
            print(f"[FAIL] Could not call {name} ({_mask_phone(phone)}): {exc}")

        time.sleep(CALL_DELAY)

    print("\nAll calls initiated. Results will be written to results.csv as calls complete.")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Twilio Owner Scanner – place outbound calls")
    parser.add_argument(
        "--input",
        default="numbers.csv",
        help="CSV file with 'name' and 'phone_number' columns (default: numbers.csv)",
    )
    args = parser.parse_args()
    place_calls(args.input)
