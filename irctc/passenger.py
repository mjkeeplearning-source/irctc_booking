"""IRCTC passenger details form filling and captcha solving."""

import base64
import json
import os
import anthropic
from playwright.async_api import Page
from irctc.human import delay, human_click, human_type, paste_text

_anthropic_client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY", ""))


async def fill_passenger_details(page: Page) -> None:
    """
    Fill the passenger details form from ticket.json and click Continue.
    Handles multiple passengers.
    """
    with open("ticket.json") as f:
        ticket = json.load(f)

    passengers = ticket.get("Passenger_Details", [])
    if not passengers:
        raise ValueError("No Passenger_Details in ticket.json")

    await page.locator("input[placeholder='Name']").first.wait_for(state="visible", timeout=30000)
    print(f"Filling details for {len(passengers)} passenger(s)...")

    for i, passenger in enumerate(passengers):
        print(f"  Passenger {i + 1}: {passenger['Name']}")
        await _fill_passenger_row(page, i, passenger)

    # Scroll to bottom and click Continue (class="train_Search btnDefault")
    # Wait for payment options to finish loading ("Please Wait" disappears)
    await page.wait_for_function(
        "() => !document.body.innerText.includes('Please Wait')",
        timeout=30000
    )
    await page.wait_for_timeout(1000)

    # Scroll to Continue button and click
    continue_btn = page.locator("button.train_Search.btnDefault").last
    await human_click(page, continue_btn)
    print("Continue clicked, waiting for next page to load...")


async def _fill_passenger_row(page: Page, index: int, passenger: dict) -> None:
    """Fill a single passenger row by index, clicking Add Passenger first if needed."""
    if index > 0:
        add_btn = page.locator("a, button, span").filter(has_text="Add Passenger").first
        await human_click(page, add_btn)
        await delay(page, 800, 1200)

    name_inputs = page.locator("input[placeholder='Name']")
    if await name_inputs.count() > index:
        await paste_text(page, name_inputs.nth(index), passenger["Name"])
        await delay(page, 200, 400)

    age_inputs = page.locator("input[formcontrolname='passengerAge']")
    if await age_inputs.count() > index:
        await paste_text(page, age_inputs.nth(index), str(passenger["Age"]))
        await delay(page, 200, 400)

    gender_selects = page.locator("select[formcontrolname='passengerGender']")
    if await gender_selects.count() > index:
        await gender_selects.nth(index).select_option(label=passenger["Gender"])

    berth_selects = page.locator("select[formcontrolname='passengerBerthChoice']")
    if await berth_selects.count() > index:
        await berth_selects.nth(index).select_option(label=passenger["Berth_Preference"])


async def solve_captcha(page: Page) -> None:
    """
    Screenshot the captcha image, use Anthropic vision to read it,
    fill the captcha input, and click Continue to reach the payment page.
    Retries up to 5 times if captcha is rejected.
    """
    await page.wait_for_timeout(2000)

    captcha_img = page.locator("img.captcha-img")
    await captcha_img.wait_for(state="visible", timeout=60000)

    captcha_input = page.locator(
        "input[id*='captcha'], input[placeholder*='captcha'], input[formcontrolname*='captcha']"
    )

    for attempt in range(1, 6):
        img_bytes = await captcha_img.screenshot()
        img_b64 = base64.standard_b64encode(img_bytes).decode()

        response = _anthropic_client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=64,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": "image/png", "data": img_b64},
                        },
                        {
                            "type": "text",
                            "text": "This is a captcha image. Return only the characters shown, nothing else.",
                        },
                    ],
                }
            ],
        )
        captcha_text = response.content[0].text.strip()
        print(f"Captcha attempt {attempt}: {captcha_text}")

        await human_type(captcha_input.first, captcha_text)
        await delay(page, 400, 700)
        await human_click(page, page.get_by_role("button", name="Continue").last)

        try:
            await captcha_img.wait_for(state="detached", timeout=5000)
            print("Payment page reached successfully")
            return
        except Exception:
            print("Captcha rejected, retrying...")
            await captcha_img.wait_for(state="visible", timeout=10000)

    raise RuntimeError("Captcha failed after 5 attempts")
