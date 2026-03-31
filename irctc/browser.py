"""Playwright browser lifecycle management with anti-bot stealth settings."""

from contextlib import asynccontextmanager
from playwright.async_api import async_playwright, Page

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Masks navigator.webdriver and other automation fingerprints
_STEALTH_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
window.chrome = {runtime: {}, loadTimes: function(){}, csi: function(){}, app: {}};
Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
Object.defineProperty(navigator, 'languages', {get: () => ['en-IN', 'en-US', 'en']});
const orig = window.navigator.permissions.query;
window.navigator.permissions.query = p =>
    p.name === 'notifications'
        ? Promise.resolve({state: Notification.permission})
        : orig(p);
"""

_LAUNCH_ARGS = [
    "--disable-blink-features=AutomationControlled",
    "--no-first-run",
    "--no-default-browser-check",
    "--disable-infobars",
    "--incognito",
]


@asynccontextmanager
async def new_page():
    """Launch a headed Chrome browser with stealth settings and yield a page."""
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            channel="chrome",
            headless=False,
            args=_LAUNCH_ARGS,
        )
        context = await browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1366, "height": 768},
            device_scale_factor=1,
            locale="en-IN",
            timezone_id="Asia/Kolkata",
            permissions=["clipboard-read", "clipboard-write"],
        )
        await context.add_init_script(_STEALTH_SCRIPT)
        page = await context.new_page()
        try:
            yield page
        finally:
            await browser.close()
