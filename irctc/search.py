"""IRCTC train search and seat availability."""

import json
import csv
from datetime import date
from playwright.async_api import Page
from irctc.human import delay, human_click, human_type


async def _close_overlays(page: Page) -> None:
    """Remove any overlays blocking interactions."""
    for sel in [".ui-widget-overlay.ui-sidebar-mask", ".ui-sidebar-active", "div.dimmer"]:
        try:
            count = await page.locator(sel).count()
            if count > 0:
                await page.eval_on_selector_all(sel, "els => els.forEach(el => el.remove())")
        except Exception:
            pass
    await page.wait_for_timeout(200)


async def _read_tab(page: Page, train_card, tab_text: str, date_cells) -> str:
    """Click a class tab and return the first date cell text, or 'N/A'."""
    await _close_overlays(page)
    tab = train_card.locator('li[role="tab"]').filter(has_text=tab_text)
    if await tab.count() > 0:
        await tab.click()
        await page.wait_for_timeout(2000)
        if await date_cells.count() > 0:
            return (await date_cells.first.inner_text()).strip().replace("\n", " | ")
    return "N/A"


_CLASS_TAB_LABELS = {
    "SL": "Sleeper (SL)",
    "3E": "AC 3 Economy (3E)",
    "3A": "AC 3 Tier (3A)",
    "2A": "AC 2 Tier (2A)",
}


async def _get_availability(page: Page, train_card, target_class: str = None) -> dict:
    """
    Click Refresh on the target class cell (or 3A if reading all) to open the tab view.
    If target_class is given, read only that class tab; otherwise read all four.
    Returns dict with keys 'SL', '3E', '3A', '2A'.
    """
    result = {"SL": "N/A", "3E": "N/A", "3A": "N/A", "2A": "N/A"}

    # Scroll train card into view
    await train_card.scroll_into_view_if_needed()
    await page.wait_for_timeout(300)
    await _close_overlays(page)

    # Click Refresh on the target class cell to open tab+date grid
    refresh_label = _CLASS_TAB_LABELS.get(target_class, "AC 3 Tier (3A)") if target_class else "AC 3 Tier (3A)"
    tds = train_card.locator("td")
    count = await tds.count()
    for i in range(count):
        td = tds.nth(i)
        txt = await td.inner_text()
        if refresh_label in txt and "Refresh" in txt:
            await td.locator("div.link").click()
            await train_card.locator("td.link.ng-star-inserted").first.wait_for(state="attached", timeout=10000)
            break

    date_cells = train_card.locator("td.link.ng-star-inserted")

    if target_class is not None:
        # Refresh already activated the target class tab — read date cells directly
        if await date_cells.count() > 0:
            result[target_class] = (await date_cells.first.inner_text()).strip().replace("\n", " | ")
    else:
        # Read all four classes
        if await date_cells.count() > 0:
            result["3A"] = (await date_cells.first.inner_text()).strip().replace("\n", " | ")
        result["SL"] = await _read_tab(page, train_card, "Sleeper (SL)", date_cells)
        result["3E"] = await _read_tab(page, train_card, "AC 3 Economy (3E)", date_cells)
        result["2A"] = await _read_tab(page, train_card, "AC 2 Tier (2A)", date_cells)

    return result


async def search_trains(page: Page) -> list[dict]:
    """
    Search trains for FROM/TO/date in ticket.json.
    Returns list of dicts with train info and 2A/3A availability.
    """
    with open("ticket.json") as f:
        ticket = json.load(f)

    from_station = ticket["FROM"]
    to_station = ticket["TO"]
    travel_date = ticket.get("DATE", date.today().strftime("%d/%m/%Y"))
    train_number = ticket.get("Train_Number")

    # Remove sidebar overlay left from login
    try:
        await page.eval_on_selector(".ui-widget-overlay.ui-sidebar-mask", "el => el.remove()")
    except Exception:
        pass
    await page.wait_for_timeout(300)

    # Fill FROM station
    from_field = page.locator("input.ui-autocomplete-input").first
    await human_click(page, from_field)
    await human_type(from_field, from_station)
    await page.locator("li.ui-autocomplete-list-item").first.wait_for(state="visible", timeout=10000)
    await human_click(page, page.locator("li.ui-autocomplete-list-item").first)
    await delay(page, 400, 700)

    # Fill TO station
    to_field = page.locator("input.ui-autocomplete-input").nth(1)
    await human_click(page, to_field)
    await human_type(to_field, to_station)
    await page.locator("li.ui-autocomplete-list-item").first.wait_for(state="visible", timeout=10000)
    await human_click(page, page.locator("li.ui-autocomplete-list-item").first)
    await delay(page, 400, 700)

    # Set date from ticket.json (format: DD/MM/YYYY)
    date_field = page.locator("input.ng-tns-c69-9")
    await human_click(page, date_field)
    await date_field.click(click_count=3)
    await human_type(date_field, travel_date)
    await page.keyboard.press("Escape")
    await delay(page, 400, 700)

    # Select quota from ticket.json if provided
    if "Quota" in ticket:
        quota = ticket["Quota"]
        quota_trigger = page.locator("p-dropdown[formcontrolname='journeyQuota'] .ui-dropdown-trigger")
        await human_click(page, quota_trigger)
        await delay(page, 400, 700)
        await human_click(page, page.locator("li.ui-dropdown-item").filter(has_text=quota).first)
        await delay(page, 400, 700)
        print(f"Quota set to: {quota}")

    # Select class from ticket.json if provided
    if "CLASS" in ticket:
        travel_class = ticket["CLASS"]
        await human_click(page, page.locator("span.ui-dropdown-label").first)
        await delay(page, 400, 700)
        await human_click(page, page.locator("li.ui-dropdown-item").filter(has_text=travel_class).first)
        await delay(page, 400, 700)
        print(f"Class set to: {travel_class}")

    # Search
    await human_click(page, page.get_by_role("button", name="Search Trains"))
    await page.locator("app-train-avl-enq").first.wait_for(state="attached", timeout=30000)

    # Collect results
    results = []
    train_cards = page.locator("app-train-avl-enq")
    total = await train_cards.count()
    print(f"Found {total} trains from {from_station} to {to_station} on {travel_date}")

    for i in range(total):
        card = train_cards.nth(i)
        name = (await card.locator(".train-heading").first.inner_text()).strip()

        # Only fetch availability for the target train and target class
        if train_number and train_number in name:
            target_class = ticket.get("Class")
            avl = await _get_availability(page, card, target_class=target_class)
            print(f"  {name} | {target_class}: {avl.get(target_class, 'N/A')}")
        else:
            avl = {"SL": "N/A", "3E": "N/A", "3A": "N/A", "2A": "N/A"}
            print(f"  {name} (skipped)")

        entry = {"train": name, "SL": avl["SL"], "3E": avl["3E"], "3A": avl["3A"], "2A": avl["2A"]}
        results.append(entry)

    return results


def save_results(results: list[dict], json_path="results.json", csv_path="results.csv") -> None:
    """Save results to JSON and CSV files."""
    with open(json_path, "w") as f:
        json.dump(results, f, indent=2)

    with open(csv_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["train", "SL", "3E", "3A", "2A"])
        writer.writeheader()
        writer.writerows(results)

    print(f"Results saved to {json_path} and {csv_path}")
