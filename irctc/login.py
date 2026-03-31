"""IRCTC login and logout automation."""

import os
from playwright.async_api import Page
from irctc.human import delay, fast_type, human_click

IRCTC_URL = "https://www.irctc.co.in/nget/train-search"


async def login(page: Page) -> None:
    """Navigate to IRCTC and log in using credentials from env."""
    userid = os.environ["userid"]
    password = os.environ["password"]

    await page.goto(IRCTC_URL, wait_until="domcontentloaded")

    # Open the nav menu as soon as the hamburger is in the DOM (element is always hidden-xs)
    await page.wait_for_selector(".h_menu_drop_button.hidden-xs", state="attached", timeout=15000)
    await page.eval_on_selector(".h_menu_drop_button.hidden-xs", "el => el.click()")

    # Click LOGIN as soon as it appears in the sidebar
    await page.wait_for_selector(".search_btn.loginText", timeout=10000)
    await page.eval_on_selector(".search_btn.loginText", "el => el.click()")
    await delay(page, 800, 1200)

    # Fill credentials and submit
    user_field = page.get_by_placeholder("User Name")
    await human_click(page, user_field)
    await fast_type(user_field, userid)
    await delay(page, 200, 400)

    pwd_field = page.get_by_placeholder("Password")
    await human_click(page, pwd_field)
    await fast_type(pwd_field, password)
    await delay(page, 200, 400)
    await pwd_field.press("Enter")

    # Wait for "MY ACCOUNT" nav link confirming login
    await page.locator("a", has_text="MY ACCOUNT").wait_for(timeout=30000)

    # Close the nav sidebar so the search form is interactive
    await page.keyboard.press("Escape")
    await delay(page, 400, 700)
    print("Login successful.")


async def logout(page: Page) -> None:
    """Log out of IRCTC."""
    # Remove any overlays that may block the logout link
    for sel in [".ui-widget-overlay", ".ui-sidebar-active"]:
        try:
            await page.eval_on_selector_all(sel, "els => els.forEach(el => el.remove())")
        except Exception:
            pass
    await page.wait_for_timeout(300)
    # Use JS to find and click the first visible Logout link
    await page.evaluate("""
        () => {
            const els = document.querySelectorAll('a, button, span');
            for (const el of els) {
                if (el.textContent.trim() === 'Logout') { el.click(); break; }
            }
        }
    """)
    await page.wait_for_load_state("domcontentloaded", timeout=10000)
    print("Logout successful.")
