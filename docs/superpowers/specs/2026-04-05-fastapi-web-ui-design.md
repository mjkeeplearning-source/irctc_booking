# FastAPI Web UI — Design Spec
Date: 2026-04-05

## Overview

Replace the `main_manual_login.py` CLI entry point with a browser-based web UI backed by FastAPI. The user fills a form, clicks Start Booking, and watches live log output as the automation runs.

Prerequisite: Chrome is already running with `--remote-debugging-port=9222` and the user is logged in to IRCTC before starting.

---

## Files

| File | Purpose |
|---|---|
| `server.py` | FastAPI app — all routes, booking task, log capture |
| `static/index.html` | Single-page UI — vanilla HTML/JS, no framework |

No changes to any `irctc/` module.

---

## API Routes

| Method | Route | Description |
|---|---|---|
| `GET` | `/` | Serves `static/index.html` |
| `GET` | `/config` | Returns current `ticket.json` as JSON (pre-populates form) |
| `POST` | `/config` | Saves form data to `ticket.json` |
| `POST` | `/start` | Launches automation as async background task; 409 if already running |
| `GET` | `/stream` | SSE endpoint — streams log lines and status events |

---

## State (`server.py`)

A module-level `BookingState` dataclass:
- `is_running: bool`
- `status: str` — one of: `idle`, `running`, `done`, `failed`
- `log_queue: asyncio.Queue` — receives captured print lines

---

## Log Capture

`sys.stdout` is replaced with a custom writer on `POST /start` that pushes each line to `log_queue`. Restored after the task completes. No changes to `irctc/` print statements.

---

## SSE Protocol (`GET /stream`)

Each log line sent as:
```
data: <line>\n\n
```

Terminal events:
```
event: done\ndata: Booking complete\n\n
event: failed\ndata: <error message>\n\n
```

Browser reconnects automatically on drop (native SSE retry).

---

## UI (`static/index.html`)

Two-panel layout:

**Left — Config Form**
- FROM, TO (text)
- DATE (date input, converted to DD/MM/YYYY for `ticket.json`)
- Train Number (text)
- Class (select: SL, 3E, 3A, 2A)
- Quota (select: GENERAL, TATKAL, LADIES, LOWER BERTH/SR.CITIZEN, PREMIUM TATKAL)
- Passenger rows: Name, Age, Gender (Male/Female/Transgender), Berth Preference (No Preference, Lower, Middle, Upper, Side Lower, Side Upper)
- "Add Passenger" button — appends a new passenger row
- "Remove" button per row (hidden when only one row)
- "Start Booking" button — POST /config then POST /start; disabled while running

**Right — Live Log**
- Status badge: Idle / Running / Done / Failed (colour-coded)
- Scrolling log area — appends SSE lines, auto-scrolls to bottom
- "Clear" button resets log display

Form pre-populated from `GET /config` on page load.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| `POST /start` while running | 409 returned; button stays disabled |
| Automation exception | Error line logged; `event: failed` sent; badge turns red |
| SSE connection drop | Browser auto-reconnects via native SSE retry |
| `ticket.json` write fails | 500 returned before starting task |

---

## Entry Point

```bash
uv run uvicorn server:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000` in browser.
