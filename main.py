"""Entry point: login, search trains, save results, logout."""

import asyncio
from dotenv import load_dotenv
from irctc.browser import new_page
from irctc.login import login, logout
from irctc.search import search_trains, save_results
from irctc.book import book_train
from irctc.passenger import fill_passenger_details, solve_captcha
from irctc.payment import select_payment_and_book

load_dotenv()


async def main():
    async with new_page() as page:
        await login(page)
        results = await search_trains(page)
        save_results(results)
        await book_train(page)
        await fill_passenger_details(page)
        await solve_captcha(page)
        await select_payment_and_book(page)
        await logout(page)
        print("Waiting 3 minutes before closing (IRCTC cooldown)...")
        await asyncio.sleep(180)


if __name__ == "__main__":
    asyncio.run(main())
