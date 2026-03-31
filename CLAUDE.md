# IRCTC Ticket Booking Automation

## Overview

Autonomous product for booking train tickets on https://www.irctc.co.in/nget/train-search.


## Development process

When instructed to build a feature:
1. Use your Atlassian tools to read the feature instructions from Jira
2. Develop the feature - do not skip any step from the feature-dev 7 step process
3. Thoroughly test the feature with unit tests and integration tests and fix any issues

## VERY IMPORTANT

- Be simple. Approach tasks in a simple, incremental way.
- Work incrementally ALWAYS. Small, simple steps. Validate and check each increment before moving on.
- Use LATEST apis as of NOW.

## MANDATORY Code Style

- Do not overengineer. Do not program defensively. Use exception managers only when needed.
- Identify root cause before fixing issues. Prove with evidence, then fix.
- Work incrementally with small steps. Validate each increment.
- Use latest library APIs.
- Use `uv` as Python package manager. Always `uv run xxx`, never `python3 xxx`, always `uv add xxx` never `pip install xxx`
- Favor clear, concise docstring comments. Be sparing with comments outside docstrings.
- Favor short modules, short methods and functions. Name things clearly.
- Never use emojis in code or in print statements or logging.
- keep README.md concise

## Important - debugging and fixing

- When troubleshooting problems, ALWAYS identify root cause BEFORE fixing.
- Reproduce consistently
- PROVE THE PROBLEM FIRST - don't guess.
- Try one test at a time. Be methodical.
- Don't jump to conclusions. Don't apply workarounds.

## Testing and Design Strategy

- **Mandatory cooling period**: Always wait at least 2 minutes between consecutive test/automation runs against IRCTC. Rapid repeated runs trigger session invalidation ("Sorry!!! Please Try again!!") due to IP-level rate limiting.
- The `tests/conftest.py` `randomize_travel_date` fixture enforces a 300s (5 min) cooldown between runs — do not reduce this.
- When designing new flow steps or tests, account for this cooling period: do not chain multiple full-flow tests in rapid succession.
- If a run fails mid-flow due to rate limiting, wait 5–10 min (or switch to mobile hotspot) before retrying.

## Project Status

### Completed

- **IR-1**: IRCTC login/logout automation
  - `irctc/browser.py` — reusable headed Chromium context
  - `irctc/login.py` — `login(page)` and `logout(page)` functions
  - `main.py` — entry point
  - Tests: `tests/test_login.py::test_login_and_logout` (passing)

- **IR-2**: Train search + targeted availability check
  - `irctc/search.py` — `search_trains(page)` and `save_results(results)`
  - Reads FROM, TO, DATE, Train_Number, Class, Quota from `ticket.json`; saves to `results.json` and `results.csv`
  - Only fetches availability for the matching train and class (optimized)
  - Selects quota via PrimeNG `p-dropdown[formcontrolname='journeyQuota']` after date selection
  - Tests: `tests/test_login.py::test_search_trains` (passing), `tests/test_login.py::test_quota_search[LADIES]` (passing), `tests/test_login.py::test_quota_search[TATKAL]` (passing)

- **IR-3**: Book train - navigate to passenger details page
  - `irctc/book.py` — `book_train(page)` function
  - Reads `Train_Number`, `Class`, `DATE` from `ticket.json`
  - Finds matching train card, clicks class tab, clicks availability cell for travel date, clicks Book Now
  - Tests: `tests/test_login.py::test_book_train` (passing)

- **IR-4**: Enter passenger details & solve captcha — full end-to-end booking flow
  - `irctc/passenger.py` — `fill_passenger_details(page)` and `solve_captcha(page)`
  - Fills Name, Age, Gender, Berth per passenger from `ticket.json` — supports multiple passengers
  - For each passenger after the first, clicks "Add Passenger" to add a new form row before filling
  - Waits for payment options to load, then clicks Continue (`button.train_Search.btnDefault`)
  - Solves captcha via Claude Haiku vision API; retries up to 5 times on rejection (detects failure by checking if `img.captcha-img` still visible)
  - Tests: `tests/test_login.py::test_passenger_details` (passing; test stops after `fill_passenger_details` — no captcha step)

- **IR-5**: End-to-end booking with payment
  - `irctc/payment.py` — `select_payment_and_book(page)` function
  - Clicks E-wallet (`span.pull-left` with text "E-Wallet"), clicks Pay & Book (`button.btn.btn-primary.hidden-xs`), waits for navigation, halts 7s for user
  - E-Wallet click: waits for element `state="visible"` (replaces fixed 2.5–4s sleep) — clicks as soon as payment page renders
  - Full flow: login → search_trains → save_results → book_train → fill_passenger_details → solve_captcha → select_payment_and_book → logout
  - Tests: `tests/test_login.py::test_e2e_booking` (passing; E-Wallet fix verified end-to-end)

- **IR-6**: Complete end-to-end booking with final CONFIRM step
  - Extended `irctc/payment.py` → `select_payment_and_book(page)` to click CONFIRM on final page
  - After Pay & Book navigates to confirmation page, waits for `button.mob-bot-btn.search_btn` with text "CONFIRM" (`state="visible"`), clicks immediately, waits for success page navigation, then halts 7s
  - Removed previous 7s manual halt before CONFIRM — replaced with smart wait
  - Full flow: login → search_trains → save_results → book_train → fill_passenger_details → solve_captcha → select_payment_and_book (E-wallet → Pay & Book → CONFIRM) → logout
  - Tests: `tests/test_login.py::test_confirm_booking` (passing; full booking confirmed end-to-end)

- **Anti-bot / stealth** (applied across all modules)
  - `irctc/browser.py` — `channel="chrome"` (real Chrome binary), `--disable-blink-features=AutomationControlled`, `--incognito`, `add_init_script` to mask `navigator.webdriver`, locale `en-IN`, timezone `Asia/Kolkata`, `device_scale_factor=1`, `permissions=["clipboard-read","clipboard-write"]`
  - `irctc/human.py` — `delay(min,max)` randomised waits, `human_click(page, locator)` mouse-move before click, `human_type(locator, text)` variable keystroke delay, `fast_type(locator, text)` instant fill for non-observed fields, `paste_text(page, locator, text)` clipboard paste for passenger Name/Age fields
  - All user interactions use `human_click` / `human_type`; login credentials use `fast_type`; passenger Name/Age use `paste_text` for speed

- **Performance optimisations**
  - Login: credentials filled via `fast_type` (instant `fill()`) instead of character-by-character; hamburger/LOGIN clicked via `wait_for_selector(state="attached")` instead of fixed 3-5s delay
  - Search date: MUST use `human_type` (keyboard events) — `fill()`/`fast_type` silently breaks Angular date binding; IRCTC searches today's date instead of the typed date even though `input_value()` shows correct value
  - Search result wait: replaced `delay(4000, 6000)` after "Search Trains" click with `app-train-avl-enq.first.wait_for(state="attached")` — fires as soon as first result is in DOM; saves ~4.9s per run (measured: 5.44s → 0.56s); `state="attached"` required — Angular renders cards as `display:none` initially so `state="visible"` times out
  - Availability class click: every class cell (SL, 3E, 3A, 2A, 1A) has its own Refresh `div.link`; click target class Refresh directly (no 3A detour) in both `search.py` and `book.py`
  - After Refresh, target class tab is already active — read date cells directly, no redundant tab click needed
  - `book_train` skips Refresh entirely when tabs already visible from search (target tab still active); removed two redundant `_close_overlays` calls saving 400ms; reduced date cell click wait from 2000ms to 500ms; total ~1900ms saved in booking step
  - Payment: replaced unconditional `delay(2500, 4000)` before E-Wallet click with `ewallet.wait_for(state="visible")` — eliminates fixed 2.5–4s sleep, clicks immediately when payment options render
  - Passenger form start: replaced `delay(2000,4000)` with `input[placeholder='Name'].first.wait_for(state="visible")` — fires as soon as form renders; saves ~1–3s
  - Passenger Name/Age fields: replaced `human_type` (character-by-character, 60–140ms/char) with `paste_text` (clipboard write + Cmd+V) — instant fill, no per-character latency
  - Captcha wait: replaced `delay(2500,3500)` after captcha Continue click with `captcha_img.wait_for(state="detached", timeout=5000)` — fires immediately on successful navigation; `TimeoutError` = rejection; saves ~2–3s per attempt
  - Refresh wait (`search.py` / `book.py`): replaced `wait_for_timeout(2000)` after Refresh click with `train_card.locator("td.link.ng-star-inserted").first.wait_for(state="attached", timeout=10000)` — fires as soon as date cells appear in DOM; saves ~1–2s
  - `human_type` delay: tightened per-character delay from 60–140ms to 40–80ms in `human.py` — applies to station and date fields only; saves ~0.3–0.5s
  - Anthropic client: moved `anthropic.Anthropic()` init to module level in `passenger.py` as `_anthropic_client` — constructed once on import instead of on every `solve_captcha` call; saves ~50–100ms
  - Station autocomplete wait (`search.py`): replaced `delay(1200,2000)` after typing FROM/TO with `li.ui-autocomplete-list-item.first.wait_for(state="visible", timeout=10000)` — fires as soon as dropdown appears; saves ~0.5–1.5s per field × 2 fields

- **Optimization Roadmap** (in order of estimated time savings)

  | # | Location | Change | Estimated saving | Status |
  |---|---|---|---|---|
  | 1 | `search.py` | Replace `delay(4000,6000)` after Search Trains with `app-train-avl-enq.first.wait_for(state="attached")` | ~4.9s | **Done** (branch `optimize/search-result-wait`) |
  | 2 | `passenger.py` | Replace `delay(2000,4000)` at start of `fill_passenger_details` with `input[placeholder='Name'].wait_for(state="visible")` | ~1–3s | **Done** |
  | 3 | `passenger.py` | Replace `delay(2500,3500)` after captcha Continue with detection of captcha disappearing or payment element appearing | ~2–3s | **Done** |
  | 4 | `search.py` / `book.py` | Replace `wait_for_timeout(2000)` after Refresh click with `td.link.ng-star-inserted.wait_for(state="attached")` | ~1–2s | **Done** |
  | 5 | `human.py` | Tighten `human_type` per-character delay from 60–140ms to 40–80ms (station/date fields only — Name/Age now use `paste_text`) | ~0.3–0.5s | **Done** |
  | 6 | `passenger.py` | Move `anthropic.Anthropic()` client init to module level instead of constructing on every `solve_captcha` call | ~50–100ms | **Done** |
  | 7 | `search.py` | Replace `delay(1200,2000)` after station autocomplete typing with `li.ui-autocomplete-list-item.wait_for(state="visible")` | ~0.5–1.5s | **Done** |

- **Test infrastructure**
  - `tests/conftest.py` — `randomize_travel_date` async fixture: uses DATE from `ticket.json` as-is (no longer overrides date), 300s cooldown between runs
  - All tests use `try/finally` to guarantee `logout(page)` even on failure
  - `test_captcha` — runs full flow through `solve_captcha` then immediately logs out (no payment); use this to verify captcha solving without risk of booking
  - `tests/test_anthropic.py::test_anthropic_api_key` — lightweight sync test to verify `ANTHROPIC_API_KEY` is valid before running captcha-dependent tests
  - `test_quota_search` is parametrized with `["LADIES", "TATKAL"]`; TATKAL overrides date to tomorrow (TATKAL only available for next-day booking)
  - IRCTC throttles repeated booking attempts on same train/date — change DATE in `ticket.json` between runs to avoid throttling; do NOT use today's date for testing
  - If "Sorry!!! Please Try again!!" appears mid-flow, wait 5–10 min before re-running; switching to mobile hotspot helps avoid IP-level throttling

### Implementation Notes
- IRCTC LOGIN button is hidden behind hamburger menu (`.h_menu_drop_button.hidden-xs`) — element is always DOM-present but never visually visible (Bootstrap `hidden-xs`); wait with `state="attached"` then JS click via `eval_on_selector`
- LOGIN button requires JS click to bypass Angular sidebar overlay (`eval_on_selector(".search_btn.loginText", "el => el.click()")`); wait for it with `wait_for_selector(".search_btn.loginText")` (visible by default is fine here)
- No CAPTCHA on login — fill credentials and press Enter
- Login confirmed by `a[has_text="MY ACCOUNT"]` appearing (not "Welcome," — text differs with real Chrome)
- Logout via JS `document.querySelectorAll` click on first "Logout" text element
- Search form: FROM = `input.ui-autocomplete-input` nth(0), TO = nth(1)
- DATE = `input.ng-tns-c69-9` — MUST use `human_type` with triple-click to clear first, then Escape to close calendar; `fill()`/`fast_type` breaks Angular binding silently (field shows correct value but IRCTC uses today's date)
- CLASS = `span.ui-dropdown-label.first` (PrimeNG dropdown; `.first` to avoid quota dropdown)
- QUOTA = `p-dropdown[formcontrolname='journeyQuota'] .ui-dropdown-trigger` — click trigger, then pick `li.ui-dropdown-item` with matching text; values: GENERAL, LADIES, LOWER BERTH/SR.CITIZEN, PERSON WITH DISABILITY, DUTY PASS, TATKAL, PREMIUM TATKAL
- TATKAL quota requires tomorrow's date (next-day booking only)
- Overlays: `_close_overlays` removes `.ui-widget-overlay.ui-sidebar-mask`, `.ui-sidebar-active`, and `div.dimmer` (header dimmer blocks clicks)
- Availability: every class cell (SL, 3E, 3A, 2A, 1A) has its own `div.link` (Refresh button); click the target class's Refresh directly → its tab becomes active → read `td.link.ng-star-inserted` immediately (no second tab click needed); when reading all classes (target_class=None), 3A Refresh is used as opener; N/A if tab not present
- ticket.json fields: FROM, TO, DATE (DD/MM/YYYY, defaults to today), Train_Number, Class (e.g. "SL", "3A"), Passenger_Details (list)
- Booking: availability cell text contains date as `%-d %b` (e.g. "22 Apr"); grid starts from the searched date (not today) — confirmed only when `human_type` is used for date field; click cell → `expect_navigation(domcontentloaded)` + click Book Now scoped to train card
- `book_train` falls back to first available train if `Train_Number` not running on selected date; triggers Refresh on target class cell of fallback train to load availability tabs
- WL (waitlist) availability cells are clickable but IRCTC shows a confirmation popup before navigating — Book Now navigation will timeout for WL tickets; use dates with CNF availability for booking
- Availability grid navigation: `span.fa.fa-chevron-right` is the next-page button; used as safety net when date not on first page (e.g. fallback train opened from today's date)
- Full flow: login → search_trains (targeted) → save_results → book_train → fill_passenger_details → solve_captcha → select_payment_and_book → logout
- Captcha: `img.captcha-img` on the page after passenger details Continue; solved via Anthropic vision API; ANTHROPIC_API_KEY must be set in `.env`; wait for `state="visible"` before screenshotting; retries up to 5x
- Passenger form: Name = `input[placeholder='Name']`, Age = `input[formcontrolname='passengerAge']`, Gender/Berth = native `<select>` (NOT p-dropdown); select_option(label=...) works; Name and Age filled via `paste_text` (clipboard paste) — do NOT use `human_type` for these fields
- Multiple passengers: form starts with 1 row; click `a/button/span` containing "Add Passenger" text before filling each additional passenger row (index > 0)
- Continue button on passenger page: `button.train_Search.btnDefault.last` (`.last` needed — same class shared with "Book Now" buttons on page); wait for "Please Wait" to disappear before clicking
- Payment: E-wallet = `span.pull-left` with text "E-Wallet"; wait for `state="visible"` before clicking (do NOT use fixed sleep — page renders asynchronously); Pay & Book = `button.btn.btn-primary.hidden-xs` with text "Pay & Book" (direct Playwright click works, no JS eval needed); wrap with `expect_navigation(wait_until="load", timeout=60000)`
- CONFIRM button: `button.mob-bot-btn.search_btn` with text "CONFIRM" (orange, `background: #fb792b`); appears on final confirmation page after Pay & Book; wait for `state="visible"` then click wrapped in `expect_navigation(wait_until="load", timeout=60000)`; halts 7s after success page loads
- Captcha retry: up to 5 attempts; after clicking Continue, wait for `img.captcha-img` to become `detached` (success = navigated away) with 5s timeout; `TimeoutError` = rejection (image still present), then wait for it to be `visible` again before next attempt
- IRCTC blocks repeated booking attempts on the same train/date — tests use random dates (1–50 days ahead) to avoid this
- IRCTC "Sorry!!! Please Try again!!" page = session invalidated by too-rapid repeated runs; wait 2+ minutes between runs (enforced by conftest cooldown)
- Real Chrome (`channel="chrome"`) renders IRCTC differently from bundled Chromium: hamburger menu not clickable via Playwright (use JS eval); "MY ACCOUNT" link is the reliable login confirmation