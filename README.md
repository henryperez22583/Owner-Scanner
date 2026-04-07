# Owner-Scanner

A Twilio-powered cold-calling bot that dials a list of phone numbers, asks
**"Hey, is this the owner?"**, captures the spoken response, and writes each
result (name + yes/no) to `results.csv`.

---

## How it works

```
numbers.csv  ──►  call_owners.py  ──►  Twilio (outbound call)
                                           │
                                    owner answers
                                           │
                                  Twilio → app.py /voice
                                      plays greeting
                                           │
                                  owner says "yes" or "no"
                                           │
                                  Twilio → app.py /gather
                                      records result
                                           │
                                       results.csv
```

1. `call_owners.py` reads your number list, places calls via the Twilio API,
   and saves a `{CallSID → name}` mapping in `pending_calls.json`.
2. When each call is answered, Twilio hits your server at `/voice`, which
   plays the greeting and opens a speech-recognition `<Gather>`.
3. The spoken reply is transcribed by Twilio and POSTed to `/gather`, which
   writes **name, phone_number, is_owner (yes/no), timestamp** to `results.csv`.

---

## Prerequisites

| Requirement | Notes |
|---|---|
| Python 3.8+ | Tested with 3.10 |
| Twilio account | [Sign up free](https://www.twilio.com/try-twilio) |
| Twilio phone number | Capable of making outbound calls |
| Public HTTPS URL | Use [ngrok](https://ngrok.com/) during development |

---

## Quick start

### 1 – Clone & install

```bash
git clone https://github.com/henryperez22583/Owner-Scanner.git
cd Owner-Scanner
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2 – Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and fill in:

| Variable | Description |
|---|---|
| `TWILIO_ACCOUNT_SID` | From the [Twilio Console](https://console.twilio.com/) |
| `TWILIO_AUTH_TOKEN` | From the Twilio Console |
| `TWILIO_FROM_NUMBER` | Your Twilio phone number in E.164 format (e.g. `+15005550006`) |
| `BASE_URL` | Public HTTPS URL where this server is reachable (see step 3) |
| `PORT` | (Optional) Flask port, default `5000` |

### 3 – Expose your local server with ngrok

During development Twilio needs to reach your laptop:

```bash
ngrok http 5000
```

Copy the `https://…ngrok.io` URL into `BASE_URL` in your `.env`.

### 4 – Add your owner numbers

Edit `numbers.csv`:

```csv
name,phone_number
John Smith,+15005550001
Jane Doe,+15005550002
Bob Johnson,+15005550003
```

- `name` – the owner's full name (used in the results list)
- `phone_number` – in E.164 format (`+1XXXXXXXXXX`)

### 5 – Start the webhook server

```bash
python app.py
```

### 6 – Place the calls

In a separate terminal:

```bash
python call_owners.py                  # uses numbers.csv by default
python call_owners.py --input my_list.csv   # custom file
```

Progress is printed to the console. Results appear in `results.csv` as each
call completes.

---

## Output – results.csv

```csv
name,phone_number,is_owner,timestamp
John Smith,+15005550001,yes,2024-01-15T10:30:45.123456
Jane Doe,+15005550002,no,2024-01-15T10:31:02.654321
```

| Column | Description |
|---|---|
| `name` | Owner's name from `numbers.csv` |
| `phone_number` | The number that was called |
| `is_owner` | `yes` if they said yes, `no` otherwise |
| `timestamp` | UTC time the response was recorded |

---

## Project layout

```
Owner-Scanner/
├── app.py               # Flask webhook server (Twilio callbacks)
├── call_owners.py       # Script: reads numbers.csv, places outbound calls
├── numbers.csv          # Input: name + phone_number (edit this)
├── results.csv          # Output: generated at runtime (git-ignored)
├── pending_calls.json   # Runtime state: CallSID → name map (git-ignored)
├── requirements.txt     # Python dependencies
├── .env.example         # Environment-variable template
└── .gitignore
```

---

## Security notes

- **Never commit `.env`** – it contains your Twilio credentials. It is listed
  in `.gitignore` by default.
- `results.csv` and `pending_calls.json` are also git-ignored since they may
  contain personal data.
- In production, run behind a proper WSGI server (e.g. `gunicorn app:app`) and
  use HTTPS only.
