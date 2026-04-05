"""Pytest fixtures for IRCTC tests."""

import asyncio
import json
import random
import pytest
import pytest_asyncio
from datetime import date, timedelta
from dotenv import load_dotenv

load_dotenv()

COOLDOWN_SECONDS = 300


@pytest_asyncio.fixture(autouse=True)
async def randomize_travel_date(request):
    """Cooldown between IRCTC integration test runs; skipped for non-async tests."""
    if not asyncio.iscoroutinefunction(request.node.function):
        yield
        return

    with open("ticket.json") as f:
        ticket = json.load(f)

    original_date = ticket.get("DATE")
    travel_date = original_date  # use date from ticket.json as-is

    print(f"Travel date: {travel_date}")
    yield

    print(f"Cooling down for {COOLDOWN_SECONDS}s before next run...")
    await asyncio.sleep(COOLDOWN_SECONDS)
