"""
app.py – Twilio Owner Scanner webhook server.

Twilio calls this server at two endpoints:
  POST /voice  – plays the greeting and starts gathering speech
  POST /gather – receives the transcribed speech, decides yes/no, writes result
"""

import csv
import json
import os
import threading
from datetime import datetime, timezone

from dotenv import load_dotenv
from flask import Flask, Response, request
from twilio.twiml.voice_response import Gather, VoiceResponse

load_dotenv()

app = Flask(__name__)

# ---------------------------------------------------------------------------
# File paths
# ---------------------------------------------------------------------------
RESULTS_FILE = os.getenv("RESULTS_FILE", "results.csv")
PENDING_FILE = os.getenv("PENDING_FILE", "pending_calls.json")

# Thread lock so concurrent webhooks don't corrupt the CSV / JSON files.
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_pending() -> dict:
    """Load the {call_sid: name} mapping from disk."""
    if not os.path.exists(PENDING_FILE):
        return {}
    with open(PENDING_FILE, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _save_pending(pending: dict) -> None:
    """Persist the {call_sid: name} mapping to disk."""
    with open(PENDING_FILE, "w", encoding="utf-8") as fh:
        json.dump(pending, fh, indent=2)


def _ensure_results_header() -> None:
    """Create results.csv with a header row if it doesn't exist yet."""
    if not os.path.exists(RESULTS_FILE):
        with open(RESULTS_FILE, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["name", "phone_number", "is_owner", "timestamp"])


def write_result(name: str, phone_number: str, is_owner: str) -> None:
    """Append one result row to results.csv (thread-safe)."""
    _ensure_results_header()
    with _lock:
        with open(RESULTS_FILE, "a", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(
                [name, phone_number, is_owner, datetime.now(timezone.utc).isoformat()]
            )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/voice", methods=["POST"])
def voice():
    """
    Twilio calls this URL when the call is answered.
    Plays the greeting and opens a speech-recognition <Gather>.
    """
    response = VoiceResponse()

    gather = Gather(
        input="speech",
        action="/gather",
        method="POST",
        timeout=5,
        speech_timeout="auto",
        language="en-US",
    )
    gather.say(
        "Hey, is this the owner?",
        voice="alice",
        language="en-US",
    )
    response.append(gather)

    # Fallback if no speech detected within the timeout.
    response.say(
        "We did not receive a response. Goodbye.",
        voice="alice",
        language="en-US",
    )
    return Response(str(response), mimetype="text/xml")


@app.route("/gather", methods=["POST"])
def gather():
    """
    Twilio calls this URL with the transcribed speech result.
    Writes the yes/no outcome to results.csv.
    """
    speech_result = request.form.get("SpeechResult", "").strip().lower()
    call_sid = request.form.get("CallSid", "")
    caller = request.form.get("To", "")      # the number that was called

    # Look up the owner's name from our pending-calls mapping.
    with _lock:
        pending = _load_pending()
        entry = pending.pop(call_sid, None)
        _save_pending(pending)

    name = entry.get("name", "Unknown") if entry is not None else "Unknown"
    phone_number = entry.get("phone_number", caller) if entry is not None else caller

    # Determine yes / no from the transcribed speech.
    is_owner = "yes" if "yes" in speech_result else "no"

    write_result(name, phone_number, is_owner)

    response = VoiceResponse()
    if is_owner == "yes":
        response.say("Thank you! Have a great day.", voice="alice", language="en-US")
    else:
        response.say(
            "Thank you for your time. Goodbye.", voice="alice", language="en-US"
        )

    return Response(str(response), mimetype="text/xml")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    _ensure_results_header()
    app.run(host="0.0.0.0", port=port, debug=False)
