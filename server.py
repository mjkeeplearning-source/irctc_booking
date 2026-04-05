"""FastAPI web server for IRCTC booking automation."""

import asyncio
import json
import sys
from dataclasses import dataclass, field

from fastapi import FastAPI, HTTPException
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
    try:
        with open("ticket.json") as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="ticket.json not found")


@app.post("/config")
async def post_config(config: TicketConfig):
    with open("ticket.json", "w") as f:
        json.dump(config.model_dump(), f, indent=4)
    return {"ok": True}


@app.post("/start")
async def start_booking():
    if state.is_running:
        return JSONResponse(status_code=409, content={"error": "Booking already running"})
    state.log_queue = asyncio.Queue()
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
