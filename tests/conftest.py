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
async def randomize_travel_date():
    """Set a random travel date 30-90 days from today in ticket.json before each test."""
    with open("ticket.json") as f:
        ticket = json.load(f)

    original_date = ticket.get("DATE")
    travel_date = original_date  # use date from ticket.json as-is

    print(f"Travel date: {travel_date}")
    yield

    print(f"Cooling down for {COOLDOWN_SECONDS}s before next run...")
    await asyncio.sleep(COOLDOWN_SECONDS)
