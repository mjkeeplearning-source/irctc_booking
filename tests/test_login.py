"""Integration tests for IRCTC login, search, and logout."""

import json
import pytest
from datetime import date, timedelta
from irctc.browser import new_page
from irctc.login import login, logout
from irctc.search import search_trains, save_results
from irctc.book import book_train
from irctc.passenger import fill_passenger_details, solve_captcha
from irctc.payment import select_payment_and_book


@pytest.mark.asyncio
async def test_login_and_logout():
    async with new_page() as page:
        await login(page)
        await logout(page)


@pytest.mark.asyncio
async def test_search_trains():
    async with new_page() as page:
        await login(page)
        try:
            results = await search_trains(page)
            save_results(results)

            assert len(results) > 0, "Expected at least one train"
            for entry in results:
                assert "train" in entry
                assert "SL" in entry
                assert "3E" in entry
                assert "3A" in entry
                assert "2A" in entry
        finally:
            await logout(page)


@pytest.mark.asyncio
async def test_book_train():
    async with new_page() as page:
        await login(page)
        try:
            results = await search_trains(page)
            save_results(results)
            await book_train(page)
        finally:
            await logout(page)


@pytest.mark.asyncio
async def test_passenger_details():
    async with new_page() as page:
        await login(page)
        try:
            results = await search_trains(page)
            save_results(results)
            await book_train(page)
            await fill_passenger_details(page)
        finally:
            await logout(page)


@pytest.mark.asyncio
async def test_captcha():
    async with new_page() as page:
        await login(page)
        try:
            results = await search_trains(page)
            save_results(results)
            await book_train(page)
            await fill_passenger_details(page)
            await solve_captcha(page)
            print("Captcha solved successfully, logging out.")
        finally:
            await logout(page)


@pytest.mark.asyncio
async def test_confirm_booking():
    async with new_page() as page:
        await login(page)
        try:
            results = await search_trains(page)
            save_results(results)
            await book_train(page)
            await fill_passenger_details(page)
            await solve_captcha(page)
            await select_payment_and_book(page)
            print("Booking complete, logging out.")
        finally:
            await logout(page)


@pytest.mark.asyncio
async def test_e2e_booking():
    async with new_page() as page:
        await login(page)
        try:
            results = await search_trains(page)
            save_results(results)
            await book_train(page)
            await fill_passenger_details(page)
            await solve_captcha(page)
            await select_payment_and_book(page)
        finally:
            await logout(page)


@pytest.mark.asyncio
@pytest.mark.parametrize("quota", ["LADIES", "TATKAL"])
async def test_quota_search(quota):
    """Test search with LADIES and TATKAL quotas. TATKAL uses tomorrow's date."""
    with open("ticket.json") as f:
        ticket = json.load(f)

    ticket["Quota"] = quota
    if quota == "TATKAL":
        ticket["DATE"] = (date.today() + timedelta(days=1)).strftime("%d/%m/%Y")
        print(f"TATKAL: date set to {ticket['DATE']}")

    with open("ticket.json", "w") as f:
        json.dump(ticket, f, indent=4)

    async with new_page() as page:
        await login(page)
        try:
            results = await search_trains(page)
            save_results(results)
            assert len(results) > 0, f"Expected trains for quota {quota}"
        finally:
            await logout(page)
