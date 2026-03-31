"""IRCTC train booking - navigate to passenger details page."""

import json
from datetime import datetime
from playwright.async_api import Page
from irctc.search import _close_overlays, _CLASS_TAB_LABELS


def _format_date(date_str: str) -> str:
    """Convert DD/MM/YYYY to display format used in IRCTC cells (e.g. '31 Mar')."""
    dt = datetime.strptime(date_str, "%d/%m/%Y")
    return dt.strftime("%-d %b")


async def book_train(page: Page) -> None:
    """
    Find train by Train_Number, click the availability cell for the travel
    date and class, then click Book Now to reach the passenger details page.
    """
    with open("ticket.json") as f:
        ticket = json.load(f)

    train_number = ticket["Train_Number"]
    travel_class = ticket["Class"]
    travel_date = ticket["DATE"]
    display_date = _format_date(travel_date)
    tab_label = _CLASS_TAB_LABELS[travel_class]

    await _close_overlays(page)

    # Find the matching train card; fall back to first available if not found
    train_cards = page.locator("app-train-avl-enq")
    total = await train_cards.count()
    train_card = None
    for i in range(total):
        card = train_cards.nth(i)
        heading = await card.locator(".train-heading").first.inner_text()
        if train_number in heading:
            train_card = card
            break

    if train_card is None:
        if total == 0:
            raise ValueError("No trains found in search results")
        train_card = train_cards.first
        heading = await train_card.locator(".train-heading").first.inner_text()
        print(f"Train {train_number} not running on {travel_date}, using first available: {heading.strip()}")
    else:
        await train_card.scroll_into_view_if_needed()

    # Trigger Refresh on the target class cell to open availability tabs
    tabs_visible = await train_card.locator('li[role="tab"]').count()
    if tabs_visible == 0:
        tds = train_card.locator("td")
        for i in range(await tds.count()):
            td = tds.nth(i)
            if tab_label in await td.inner_text() and "Refresh" in await td.inner_text():
                await td.locator("div.link").click()
                await train_card.locator("td.link.ng-star-inserted").first.wait_for(state="attached", timeout=10000)
                break

    # Click the availability cell for the travel date, navigating forward if needed
    date_cells = train_card.locator("td.link.ng-star-inserted")
    next_btn = train_card.locator("span.fa.fa-chevron-right")
    clicked = False

    for page_num in range(20):  # up to 20 pages covers 120+ running dates
        for i in range(await date_cells.count()):
            cell = date_cells.nth(i)
            text = await cell.inner_text()
            if display_date in text:
                await cell.click()
                await page.wait_for_timeout(500)
                clicked = True
                break
        if clicked:
            break
        if await next_btn.count() > 0:
            print(f"Date not on page {page_num + 1}, clicking next...")
            await next_btn.click()
            await page.wait_for_timeout(1500)
        else:
            break

    if not clicked:
        raise ValueError(f"No availability cell found for date {display_date}")

    # Click Book Now and wait for navigation to passenger details page
    async with page.expect_navigation(wait_until="domcontentloaded", timeout=30000):
        await train_card.get_by_role("button", name="Book Now").click()

    print(f"Passenger details page reached: train {train_number}, class {travel_class}, date {travel_date}")
