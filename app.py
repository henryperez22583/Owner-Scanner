"""
app.py — Flask webhook server that handles the Twilio call flow.

Twilio calls this server at two endpoints:
  POST /answer  — called when the recipient picks up; plays the question and
                  gathers a spoken or keypad (1/2) response.
  POST /result  — called after Twilio processes the gathered input; records
                  the yes/no answer and appends it to results.csv.
"""

import csv
import os
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, request
from twilio.twiml.voice_response import Gather, VoiceResponse

load_dotenv()

app = Flask(__name__)

RESULTS_FILE = os.path.join(os.path.dirname(__file__), "results.csv")


def _append_result(name: str, phone: str, answer: str) -> None:
    """Append a single row to results.csv, creating the file with a header if needed."""
    file_exists = os.path.isfile(RESULTS_FILE)
    with open(RESULTS_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["name", "phone", "is_owner", "timestamp"])
        writer.writerow([name, phone, answer, datetime.utcnow().isoformat()])


@app.route("/answer", methods=["POST"])
def answer():
    """
    Initial webhook: plays the greeting and gathers the caller's response.

    Accepts spoken digits (1 = yes, 2 = no) or spoken words 'yes' / 'no'.
    """
    response = VoiceResponse()

    gather = Gather(
        num_digits=1,
        action="/result",
        method="POST",
        timeout=10,
        speech_timeout="auto",
        input="dtmf speech",
    )
    gather.say(
        "Hello! This is an automated call. "
        "We are trying to reach the owner of this number. "
        "If you are the owner, press 1 or say yes. "
        "If you are not the owner, press 2 or say no.",
        voice="Polly.Joanna",
    )
    response.append(gather)

    # If no input was gathered, redirect back to this endpoint once more.
    response.redirect("/answer", method="POST")
    return str(response), 200, {"Content-Type": "text/xml"}


@app.route("/result", methods=["POST"])
def result():
    """
    Result webhook: receives the gathered input and writes the outcome to
    results.csv.
    """
    name = request.args.get("name", "Unknown")
    phone = request.args.get("phone", request.form.get("To", "Unknown"))

    # Twilio sends 'Digits' for keypad input and 'SpeechResult' for speech.
    digits = request.form.get("Digits", "").strip()
    speech = request.form.get("SpeechResult", "").strip().lower()

    is_owner: str
    if digits == "1" or (speech and "yes" in speech):
        is_owner = "yes"
    elif digits == "2" or (speech and "no" in speech):
        is_owner = "no"
    else:
        is_owner = "unclear"

    _append_result(name, phone, is_owner)

    response = VoiceResponse()
    if is_owner == "yes":
        response.say(
            "Thank you! We have noted that you are the owner. Goodbye!",
            voice="Polly.Joanna",
        )
    elif is_owner == "no":
        response.say(
            "Thank you for letting us know. Goodbye!",
            voice="Polly.Joanna",
        )
    else:
        response.say(
            "We could not understand your response. Goodbye!",
            voice="Polly.Joanna",
        )
    response.hangup()
    return str(response), 200, {"Content-Type": "text/xml"}


if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    app.run(debug=False, port=port)
