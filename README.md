# Owner-Scanner

Automated Twilio-powered cold-calling tool that dials a list of phone numbers,
asks each recipient *"Is this the owner?"*, and logs each answer to a CSV file.

---

## How It Works

1. **`caller.py`** reads your contact list from `contacts.csv` and places
   outbound calls via the Twilio REST API.
2. **`app.py`** is a small Flask webhook server that Twilio calls back to play
   the question and collect a spoken or keypad response.
3. Results (name, phone, yes/no, timestamp) are appended to **`results.csv`**
   in real time.

---

## Prerequisites

* Python 3.10+
* A [Twilio](https://www.twilio.com/) account with:
  * An Account SID and Auth Token
  * A Twilio phone number capable of making voice calls
* A publicly reachable URL for the Flask server (e.g. via
  [ngrok](https://ngrok.com/): `ngrok http 5000`)

---

## Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure credentials
cp .env.example .env
# Edit .env and fill in your Twilio credentials and webhook URL

# 3. Add your contacts
# Edit contacts.csv — one row per contact:
#   name,phone
#   John Smith,+15550001111
```

---

## Usage

### Step 1 — Start the webhook server

```bash
python app.py
```

In a separate terminal, expose it publicly (if running locally):

```bash
ngrok http 5000
# Copy the https://... URL into WEBHOOK_BASE_URL in your .env
```

### Step 2 — Dial your contacts

```bash
python caller.py
```

The script dials each number in `contacts.csv`.  When a recipient answers,
Twilio plays:

> *"Hello! This is an automated call. We are trying to reach the owner of this
> number. If you are the owner, press 1 or say yes. If you are not the owner,
> press 2 or say no."*

### Step 3 — Check results

Open **`results.csv`** to see who said yes and who said no:

```
name,phone,is_owner,timestamp
John Smith,+15550001111,yes,2024-01-15T12:00:00
Jane Doe,+15550002222,no,2024-01-15T12:00:12
```

---

## File Overview

| File | Purpose |
|------|---------|
| `contacts.csv` | Input — list of names and phone numbers to call |
| `results.csv` | Output — call results (yes / no / unclear) |
| `caller.py` | Places outbound calls via Twilio |
| `app.py` | Flask server — handles Twilio webhooks and records answers |
| `.env.example` | Template for credentials and settings |
| `requirements.txt` | Python dependencies |

---

## Environment Variables

| Variable | Description |
|----------|-------------|
| `TWILIO_ACCOUNT_SID` | Your Twilio Account SID |
| `TWILIO_AUTH_TOKEN` | Your Twilio Auth Token |
| `TWILIO_FROM_NUMBER` | Your Twilio phone number (E.164 format, e.g. `+15551234567`) |
| `WEBHOOK_BASE_URL` | Public base URL of your Flask server |
| `CALL_DELAY_SECONDS` | Seconds to wait between calls (default: `5`) |