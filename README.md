# IRCTC Ticket Booking Automation

> **DEMO PROJECT** — This project was built to showcase the capabilities of
> [Claude Code](https://claude.ai/code) as an AI-powered software engineering
> assistant. It is **not intended for commercial use**.

## Overview

Automates train ticket booking on [IRCTC](https://www.irctc.co.in/nget/train-search)
using Playwright (headed Chrome) and the Anthropic API for captcha solving.

## Booking Flow

```
┌─────────┐     ┌────────────────┐     ┌──────────────────┐     ┌───────────┐
│  Login  │────▶│  Search Trains │────▶│ Check Availability│────▶│ Book Train│
└─────────┘     └────────────────┘     └──────────────────┘     └─────┬─────┘
                                                                        │
                ┌──────────┐     ┌────────────────┐     ┌──────────────▼──────┐
                │  Logout  │◀────│ Confirm Booking │◀────│ Passenger Details + │
                └──────────┘     └────────────────┘     │   Captcha Solving   │
                                          ▲              └─────────────────────┘
                                          │
                                 ┌────────┴────────┐
                                 │ E-Wallet Payment │
                                 └─────────────────┘
```

## Requirements

- Python 3.12+
- [uv](https://github.com/astral-sh/uv)
- Google Chrome installed
- An Anthropic API key

## Setup

```bash
uv sync
uv run playwright install chrome
cp .env.example .env   # add your ANTHROPIC_API_KEY
```

`.env`:
```
ANTHROPIC_API_KEY=sk-ant-...
```

## Running the Full Booking Flow

1. **Configure your journey** in `ticket.json`:

```json
{
  "FROM": "AGC",
  "TO": "GWL",
  "DATE": "29/04/2026",
  "Train_Number": "12138",
  "Class": "SL",
  "Quota": "GENERAL",
  "Passenger_Details": [
    { "Name": "John Doe", "Age": 30, "Gender": "Male", "Berth_Preference": "No Preference" }
  ]
}
```

2. **Run the automation**:

```bash
uv run python main.py
```

A Chrome browser window will open and complete the entire booking automatically —
from login through to the final confirmation. The browser halts for 7 seconds on
the success page so you can note the booking details before it logs out.

> **Note**: Ensure your IRCTC E-Wallet has sufficient balance before running.

## Tests

```bash
uv run pytest tests/test_anthropic.py -s                    # verify API key
uv run pytest tests/test_login.py::test_captcha -s          # full flow up to captcha, no booking
uv run pytest tests/test_login.py::test_confirm_booking -s  # full end-to-end including CONFIRM
uv run pytest tests/test_login.py -s -k test_name          # individual flow steps
```

> **Warning**: `test_confirm_booking` performs a real booking. Ensure `ticket.json` has the correct train/date/passenger before running.

> Wait at least 5 minutes between full-flow test runs to avoid IRCTC rate limiting.

## Disclaimer

This project is a **technology demonstration only**. It must not be used for
commercial purposes, resale, or to violate IRCTC's terms of service. Use
responsibly and at your own risk.
