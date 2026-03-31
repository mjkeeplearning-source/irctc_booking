"""IRCTC payment page - select E-wallet, confirm booking, wait for success."""

from playwright.async_api import Page
from irctc.human import delay, human_click


async def select_payment_and_book(page: Page) -> None:
    """
    Click E-wallet, Pay & Book, then CONFIRM to complete the booking.
    Waits for the booking success page and halts 7s for the user to see the result.
    """
    # Wait for E-wallet option to appear and click it
    ewallet = page.locator("span.pull-left", has_text="E-Wallet").first
    await ewallet.wait_for(state="visible", timeout=30000)
    await human_click(page, ewallet)
    await delay(page, 800, 1500)
    print("E-wallet selected")

    # Click Pay & Book and wait for navigation to confirmation page
    pay_btn = page.locator("button.btn.btn-primary.hidden-xs", has_text="Pay & Book").first
    await pay_btn.wait_for(state="visible", timeout=10000)
    async with page.expect_navigation(wait_until="load", timeout=60000):
        await human_click(page, pay_btn)
    print("Confirmation page loaded")

    # Wait for CONFIRM button and click it immediately
    confirm_btn = page.locator("button.mob-bot-btn.search_btn", has_text="CONFIRM").first
    await confirm_btn.wait_for(state="visible", timeout=30000)
    async with page.expect_navigation(wait_until="load", timeout=60000):
        await human_click(page, confirm_btn)
    print("Booking confirmed — success page loaded")

    await page.wait_for_timeout(7000)
