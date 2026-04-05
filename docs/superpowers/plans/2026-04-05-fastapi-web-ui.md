# FastAPI Web UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a FastAPI web server with a single-page HTML UI that lets users configure and start IRCTC bookings from a browser.

**Architecture:** `server.py` exposes REST + SSE routes; `static/index.html` is a two-panel single-page UI. `sys.stdout` is redirected to an `asyncio.Queue` on booking start; the SSE endpoint streams from that queue. No changes to any `irctc/` module.

**Tech Stack:** FastAPI, uvicorn, vanilla HTML/JS (no framework)

---

### Task 1: Add dependencies

**Files:**
- Modify: `pyproject.toml`

- [ ] **Step 1: Add fastapi and uvicorn**

```bash
uv add fastapi uvicorn
```

- [ ] **Step 2: Verify install**

```bash
uv run python -c "import fastapi, uvicorn; print('ok')"
```
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add pyproject.toml uv.lock
git commit -m "chore: add fastapi and uvicorn"
```

---

### Task 2: server.py — state, log capture, and config routes

**Files:**
- Create: `static/` (empty directory, needed for StaticFiles mount)
- Create: `server.py`
- Create: `tests/test_server.py`

- [ ] **Step 1: Create static directory**

```bash
mkdir -p static
```

- [ ] **Step 2: Write failing tests**

Create `tests/test_server.py`:

```python
"""Tests for FastAPI server routes."""

import json
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def reset_state():
    from server import state
    state.is_running = False
    state.status = "idle"
    yield
    state.is_running = False
    state.status = "idle"


def test_get_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ticket = {
        "FROM": "NDLS", "TO": "BCT", "DATE": "10/04/2026",
        "Train_Number": "12951", "Class": "3A", "Quota": "GENERAL",
        "Passenger_Details": [],
    }
    (tmp_path / "ticket.json").write_text(json.dumps(ticket))

    from server import app
    client = TestClient(app)
    response = client.get("/config")
    assert response.status_code == 200
    assert response.json()["FROM"] == "NDLS"
    assert response.json()["Train_Number"] == "12951"


def test_post_config(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ticket.json").write_text("{}")

    from server import app
    client = TestClient(app)
    payload = {
        "FROM": "NDLS", "TO": "BCT", "DATE": "10/04/2026",
        "Train_Number": "12951", "Class": "3A", "Quota": "GENERAL",
        "Passenger_Details": [
            {"Name": "Test User", "Age": 30, "Gender": "Male", "Berth_Preference": "Lower"}
        ],
    }
    response = client.post("/config", json=payload)
    assert response.status_code == 200
    saved = json.loads((tmp_path / "ticket.json").read_text())
    assert saved["FROM"] == "NDLS"
    assert saved["Passenger_Details"][0]["Name"] == "Test User"


def test_start_returns_409_when_running():
    from server import app, state
    state.is_running = True
    client = TestClient(app)
    response = client.post("/start")
    assert response.status_code == 409
```

- [ ] **Step 3: Run tests — verify they fail**

```bash
uv run pytest tests/test_server.py -v
```
Expected: ImportError or 3 FAILs (server.py does not exist yet)

- [ ] **Step 4: Create server.py**

```python
"""FastAPI web server for IRCTC booking automation."""

import asyncio
import json
import sys
from dataclasses import dataclass, field

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from irctc.browser import connect_page
from irctc.login import wait_for_handoff, logout
from irctc.search import search_trains, save_results
from irctc.book import book_train
from irctc.passenger import fill_passenger_details, solve_captcha
from irctc.payment import select_payment_and_book


@dataclass
class BookingState:
    is_running: bool = False
    status: str = "idle"
    log_queue: asyncio.Queue = field(default_factory=asyncio.Queue)


state = BookingState()


class LogCapture:
    """Redirects sys.stdout to push lines into log_queue."""

    def __init__(self, queue: asyncio.Queue):
        self._queue = queue
        self._original = sys.stdout

    def write(self, text: str) -> None:
        self._original.write(text)
        if text.strip():
            self._queue.put_nowait(text.rstrip())

    def flush(self) -> None:
        self._original.flush()

    def __enter__(self):
        sys.stdout = self
        return self

    def __exit__(self, *args):
        sys.stdout = self._original


class PassengerModel(BaseModel):
    Name: str
    Age: int
    Gender: str
    Berth_Preference: str


class TicketConfig(BaseModel):
    FROM: str
    TO: str
    DATE: str
    Train_Number: str
    Class: str
    Quota: str = "GENERAL"
    Passenger_Details: list[PassengerModel]


app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def index():
    return FileResponse("static/index.html")


@app.get("/config")
async def get_config():
    with open("ticket.json") as f:
        return json.load(f)


@app.post("/config")
async def post_config(config: TicketConfig):
    with open("ticket.json", "w") as f:
        json.dump(config.model_dump(), f, indent=4)
    return {"ok": True}


@app.post("/start")
async def start_booking():
    if state.is_running:
        return JSONResponse(status_code=409, content={"error": "Booking already running"})
    state.is_running = True
    state.status = "running"
    asyncio.create_task(_run_booking())
    return {"ok": True}


@app.get("/stream")
async def stream_logs():
    async def generate():
        while state.is_running or not state.log_queue.empty():
            try:
                line = await asyncio.wait_for(state.log_queue.get(), timeout=1.0)
                yield f"data: {line}\n\n"
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
        yield f"event: {state.status}\ndata: {state.status}\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


async def _run_booking():
    try:
        async with connect_page() as page:
            with LogCapture(state.log_queue):
                await wait_for_handoff(page)
                results = await search_trains(page)
                save_results(results)
                await book_train(page)
                await fill_passenger_details(page)
                await solve_captcha(page)
                await select_payment_and_book(page)
                await logout(page)
        state.status = "done"
    except Exception as e:
        state.log_queue.put_nowait(f"ERROR: {e}")
        state.status = "failed"
    finally:
        state.is_running = False
```

- [ ] **Step 5: Run tests — verify they pass**

```bash
uv run pytest tests/test_server.py -v
```
Expected: 3 PASSes

- [ ] **Step 6: Commit**

```bash
git add server.py static/ tests/test_server.py
git commit -m "feat: add FastAPI server with state, log capture, and config routes"
```

---

### Task 3: Create static/index.html

**Files:**
- Create: `static/index.html`

- [ ] **Step 1: Create static/index.html**

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>IRCTC Booking</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: sans-serif; font-size: 14px; background: #f5f5f5; }
    .container { display: flex; gap: 16px; padding: 16px; height: 100vh; }
    .panel { background: white; border-radius: 8px; padding: 16px; overflow-y: auto; }
    .form-panel { flex: 1; }
    .log-panel { flex: 1; display: flex; flex-direction: column; }
    h2 { margin-bottom: 12px; font-size: 16px; }
    .field { margin-bottom: 10px; }
    label { display: block; font-weight: bold; margin-bottom: 3px; }
    input, select { width: 100%; padding: 6px 8px; border: 1px solid #ccc; border-radius: 4px; }
    .passenger-row { border: 1px solid #eee; border-radius: 4px; padding: 10px; margin-bottom: 8px; position: relative; }
    .passenger-row h4 { margin-bottom: 8px; font-size: 13px; color: #555; }
    .passenger-grid { display: grid; grid-template-columns: 2fr 1fr 1fr 2fr; gap: 8px; }
    .remove-btn { position: absolute; top: 8px; right: 8px; background: none; border: none; color: #c00; cursor: pointer; font-size: 16px; line-height: 1; }
    .add-btn { background: none; border: 1px solid #0066cc; color: #0066cc; padding: 6px 12px; border-radius: 4px; cursor: pointer; margin-bottom: 12px; width: 100%; }
    .start-btn { width: 100%; padding: 10px; background: #0066cc; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 15px; margin-top: 4px; }
    .start-btn:disabled { background: #aaa; cursor: not-allowed; }
    .badge { display: inline-block; padding: 3px 10px; border-radius: 12px; font-size: 12px; font-weight: bold; margin-bottom: 8px; }
    .badge.idle { background: #eee; color: #555; }
    .badge.running { background: #fff3cd; color: #856404; }
    .badge.done { background: #d4edda; color: #155724; }
    .badge.failed { background: #f8d7da; color: #721c24; }
    #log { flex: 1; background: #1e1e1e; color: #d4d4d4; font-family: monospace; font-size: 12px; padding: 10px; border-radius: 4px; overflow-y: auto; white-space: pre-wrap; word-break: break-word; min-height: 200px; }
    .log-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
    .clear-btn { background: none; border: 1px solid #ccc; padding: 3px 8px; border-radius: 4px; cursor: pointer; font-size: 12px; }
  </style>
</head>
<body>
<div class="container">
  <div class="panel form-panel">
    <h2>Booking Config</h2>
    <div class="field"><label>FROM</label><input id="from" type="text" placeholder="e.g. NDLS"></div>
    <div class="field"><label>TO</label><input id="to" type="text" placeholder="e.g. BCT"></div>
    <div class="field"><label>DATE (DD/MM/YYYY)</label><input id="date" type="text" placeholder="e.g. 10/04/2026"></div>
    <div class="field"><label>Train Number</label><input id="train" type="text" placeholder="e.g. 12951"></div>
    <div class="field">
      <label>Class</label>
      <select id="class">
        <option value="SL">SL - Sleeper</option>
        <option value="3E">3E - AC 3 Economy</option>
        <option value="3A" selected>3A - AC 3 Tier</option>
        <option value="2A">2A - AC 2 Tier</option>
      </select>
    </div>
    <div class="field">
      <label>Quota</label>
      <select id="quota">
        <option value="GENERAL" selected>GENERAL</option>
        <option value="TATKAL">TATKAL</option>
        <option value="PREMIUM TATKAL">PREMIUM TATKAL</option>
        <option value="LADIES">LADIES</option>
        <option value="LOWER BERTH/SR.CITIZEN">LOWER BERTH / SR. CITIZEN</option>
      </select>
    </div>

    <h2 style="margin-top:16px">Passengers</h2>
    <div id="passengers"></div>
    <button class="add-btn" onclick="addPassenger()">+ Add Passenger</button>
    <button class="start-btn" id="startBtn" onclick="startBooking()">Start Booking</button>
  </div>

  <div class="panel log-panel">
    <div class="log-header">
      <span id="badge" class="badge idle">Idle</span>
      <button class="clear-btn" onclick="clearLog()">Clear</button>
    </div>
    <div id="log"></div>
  </div>
</div>

<script>
  const GENDERS = ["Male", "Female", "Transgender"];
  const BERTHS = ["No Preference", "Lower", "Middle", "Upper", "Side Lower", "Side Upper"];
  let passengerCount = 0;
  let eventSource = null;

  function addPassenger(data = {}) {
    passengerCount++;
    const idx = passengerCount;
    const div = document.createElement("div");
    div.className = "passenger-row";
    div.id = `pax-${idx}`;
    div.innerHTML = `
      <h4>Passenger ${idx}</h4>
      <button class="remove-btn" onclick="removePassenger(${idx})">x</button>
      <div class="passenger-grid">
        <div><label>Name</label><input id="name-${idx}" value="${data.Name || ''}"></div>
        <div><label>Age</label><input id="age-${idx}" type="number" value="${data.Age || ''}"></div>
        <div><label>Gender</label>
          <select id="gender-${idx}">
            ${GENDERS.map(g => `<option${g === data.Gender ? ' selected' : ''}>${g}</option>`).join('')}
          </select>
        </div>
        <div><label>Berth</label>
          <select id="berth-${idx}">
            ${BERTHS.map(b => `<option${b === data.Berth_Preference ? ' selected' : ''}>${b}</option>`).join('')}
          </select>
        </div>
      </div>`;
    document.getElementById("passengers").appendChild(div);
    updateRemoveButtons();
  }

  function removePassenger(idx) {
    document.getElementById(`pax-${idx}`).remove();
    updateRemoveButtons();
  }

  function updateRemoveButtons() {
    const rows = document.querySelectorAll(".passenger-row");
    rows.forEach(r => {
      r.querySelector(".remove-btn").style.display = rows.length > 1 ? "block" : "none";
    });
  }

  function getPassengers() {
    return Array.from(document.querySelectorAll(".passenger-row")).map(row => {
      const idx = row.id.split("-")[1];
      return {
        Name: document.getElementById(`name-${idx}`).value,
        Age: parseInt(document.getElementById(`age-${idx}`).value),
        Gender: document.getElementById(`gender-${idx}`).value,
        Berth_Preference: document.getElementById(`berth-${idx}`).value,
      };
    });
  }

  function setStatus(status) {
    const badge = document.getElementById("badge");
    badge.className = `badge ${status}`;
    badge.textContent = status.charAt(0).toUpperCase() + status.slice(1);
  }

  function appendLog(line) {
    const log = document.getElementById("log");
    log.textContent += line + "\n";
    log.scrollTop = log.scrollHeight;
  }

  function clearLog() {
    document.getElementById("log").textContent = "";
  }

  async function startBooking() {
    const config = {
      FROM: document.getElementById("from").value,
      TO: document.getElementById("to").value,
      DATE: document.getElementById("date").value,
      Train_Number: document.getElementById("train").value,
      Class: document.getElementById("class").value,
      Quota: document.getElementById("quota").value,
      Passenger_Details: getPassengers(),
    };

    await fetch("/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(config),
    });

    const res = await fetch("/start", { method: "POST" });
    if (res.status === 409) {
      appendLog("A booking is already running.");
      return;
    }

    document.getElementById("startBtn").disabled = true;
    setStatus("running");
    startStream();
  }

  function startStream() {
    if (eventSource) eventSource.close();
    eventSource = new EventSource("/stream");

    eventSource.onmessage = e => appendLog(e.data);

    eventSource.addEventListener("done", () => {
      setStatus("done");
      document.getElementById("startBtn").disabled = false;
      eventSource.close();
    });

    eventSource.addEventListener("failed", e => {
      setStatus("failed");
      appendLog("FAILED: " + e.data);
      document.getElementById("startBtn").disabled = false;
      eventSource.close();
    });

    eventSource.onerror = () => {
      if (eventSource.readyState === EventSource.CLOSED) {
        document.getElementById("startBtn").disabled = false;
      }
    };
  }

  async function loadConfig() {
    try {
      const res = await fetch("/config");
      if (!res.ok) { addPassenger(); return; }
      const t = await res.json();
      document.getElementById("from").value = t.FROM || "";
      document.getElementById("to").value = t.TO || "";
      document.getElementById("date").value = t.DATE || "";
      document.getElementById("train").value = t.Train_Number || "";
      document.getElementById("class").value = t.Class || "3A";
      document.getElementById("quota").value = t.Quota || "GENERAL";
      const pax = t.Passenger_Details || [];
      if (pax.length === 0) { addPassenger(); return; }
      pax.forEach(p => addPassenger(p));
    } catch {
      addPassenger();
    }
  }

  loadConfig();
</script>
</body>
</html>
```

- [ ] **Step 2: Start the server and verify the UI loads**

```bash
uv run uvicorn server:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000`.

Expected:
- Two-panel layout renders
- Form pre-populated from `ticket.json`
- One passenger row visible
- "Add Passenger" adds a second row; "x" removes it (hidden when only one row)
- Status badge shows "Idle"

- [ ] **Step 3: Commit**

```bash
git add static/index.html
git commit -m "feat: add single-page booking UI"
```

---

### Task 4: Manual end-to-end test

- [ ] **Step 1: Ensure Chrome is running with debug port and user is logged in**

```bash
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --remote-debugging-port=9222 \
  --disable-blink-features=AutomationControlled \
  --user-data-dir=/tmp/irctc-session
```

Log in to IRCTC manually in that Chrome window.

- [ ] **Step 2: Start the server**

```bash
uv run uvicorn server:app --host 0.0.0.0 --port 8000
```

- [ ] **Step 3: Fill form and start booking**

Open `http://localhost:8000`, fill in all fields, click "Start Booking".

Expected:
- Status badge changes to "Running"
- Log panel streams live output (Handoff complete, search results, etc.)
- On completion: badge turns green "Done", Start Booking button re-enables
- On error: badge turns red "Failed", error line appears in log

- [ ] **Step 4: Commit spec and plan**

```bash
git add docs/
git commit -m "docs: add FastAPI web UI spec and implementation plan"
```
