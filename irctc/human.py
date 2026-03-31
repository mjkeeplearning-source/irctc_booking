"""Human-like interaction helpers to avoid bot detection."""

import random
from playwright.async_api import Page, Locator


async def delay(page: Page, min_ms: int = 300, max_ms: int = 900) -> None:
    """Wait a random human-like interval."""
    await page.wait_for_timeout(random.randint(min_ms, max_ms))


async def human_click(page: Page, locator: Locator) -> None:
    """Move mouse to element, pause briefly, then click."""
    try:
        await locator.scroll_into_view_if_needed(timeout=3000)
    except Exception:
        pass
    box = await locator.bounding_box()
    if box:
        # Move to a random point within the element
        x = box["x"] + random.uniform(box["width"] * 0.3, box["width"] * 0.7)
        y = box["y"] + random.uniform(box["height"] * 0.3, box["height"] * 0.7)
        await page.mouse.move(x, y, steps=random.randint(5, 15))
        await delay(page, 80, 250)
    await locator.click()


async def human_type(locator: Locator, text: str) -> None:
    """Type text with variable per-character delay to mimic human typing."""
    await locator.fill("")
    await locator.type(text, delay=random.randint(40, 80))


async def fast_type(locator: Locator, text: str) -> None:
    """Fill field instantly — use for non-observed fields like credentials."""
    await locator.fill(text)


async def paste_text(page: Page, locator: Locator, text: str) -> None:
    """Write text to clipboard and paste into field — faster than character-by-character typing."""
    await locator.fill("")
    await locator.click()
    await page.evaluate(f"navigator.clipboard.writeText({text!r})")
    await page.keyboard.press("Meta+V")
