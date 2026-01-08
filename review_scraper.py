# Used this to scrape the reviews off google maps reviews
# might have to change the CSS elements every now and then if the scraper doesn't work

import asyncio
import random
import re
import pandas as pd
import logging
import json
import os
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "data", "to_be_scraped")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "restaurant_reviews")

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Edge/119.0.2151.44',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/119.0',
]

PROXIES = [None]

async def random_delay(min_delay=0.1, max_delay=0.3):
    await asyncio.sleep(random.uniform(min_delay, max_delay))

async def handle_consent_dialog(page):
    try:
        accept_button = page.locator('button:has-text("Accept all"), button:has-text("Reject all")').first
        await accept_button.wait_for(timeout=3000)
        if await accept_button.is_visible():
            logger.info("Clicked consent dialog")
            await accept_button.click()
            await random_delay()
    except PlaywrightTimeoutError:
        logger.info("Consent dialog not found")
    except Exception as e:
        logger.warning(f"Could not handle consent dialog: {e}")

async def navigate_to_reviews(page):
    try:
        reviews_tab = page.get_by_role("tab", name=re.compile("Reviews|reviews", re.IGNORECASE))
        if await reviews_tab.is_visible():
            await reviews_tab.click()
            await page.wait_for_timeout(2000)
            logger.info("Navigated to reviews section")
            return True
        else:
            await page.wait_for_timeout(5000) # remove this and sometimes the scraper just stops working
            logger.warning("Reviews tab not found")
            return False
    except Exception as e:
        logger.error(f"Error navigating to reviews: {e}")
        return False


async def scroll_and_extract_reviews(page, max_scrolls=100, max_reviews=1000):
    logger.info("Starting to scroll and extract reviews...")

    scrollable_selector = 'div.section-layout.section-scrollbox.scrollable-y'
    fallback_selector = 'div.m6QErb.DxyBCb.kA9KIf.dS8AEf'
    seen_ids = set()
    reviews_data = []
    stagnant_rounds = 0
    min_new_reviews = 2

    for scroll_num in range(max_scrolls):
        if len(seen_ids) >= max_reviews:
            logger.info(f"Reached max reviews ({max_reviews}); stopping scroll.")
            break

        scrolled = await page.evaluate(f"""() => {{
            const el = document.querySelector('{scrollable_selector}') 
                    || document.querySelector('{fallback_selector}');
            if (el) {{
                el.scrollBy(0, el.scrollHeight);
                return true;
            }}
            return false;
        }}""")

        if not scrolled:
            logger.warning("Could not find scrollable review container.")
            break

        await page.wait_for_timeout(random.randint(300, 500))

        # expand "more" button
        try:
            while True:
                # find all expandable review containers
                expandable = page.locator(
                    'button:has-text("More") >> xpath=../..'
                )

                count = await expandable.count()
                if count == 0:
                    break

                clicked_any = False

                for i in range(count):
                    container = expandable.nth(i)

                    # find the visible text span inside the review
                    snippet = container.locator('.wiI7pd')

                    if await snippet.count() == 0:
                        continue

                    text = (await snippet.inner_text()).strip()

                    # click if there's "…" at the end
                    if text.endswith("…"):
                        try:
                            btn = container.locator('button:has-text("More")')
                            await btn.click()
                            await page.wait_for_timeout(120)
                            clicked_any = True
                        except:
                            continue

                if not clicked_any:
                    break

        except Exception as e:
            logger.debug(f"Error expanding only-truncated buttons: {e}")

        all_reviews = await page.evaluate("""
        () => {
            const nodes = document.querySelectorAll('[data-review-id]');
            return Array.from(nodes).map(n => ({
                id: n.getAttribute('data-review-id'),
                author: n.querySelector('.d4r55')?.innerText || "",
                rating: n.querySelector('[aria-label*="star"]')?.getAttribute('aria-label') || "",
                text: n.querySelector('.wiI7pd')?.innerText || "",
                date: n.querySelector('.rsqaWe')?.innerText || ""
            }));
        }
        """)
        current_new = 0

        for r in all_reviews:
            review_id = r["id"]
            if not review_id or review_id in seen_ids:
                continue

            seen_ids.add(review_id)
            current_new += 1

            rating_val = None
            if r["rating"]:
                try:
                    rating_val = int(r["rating"].split()[0])
                except:
                    rating_val = None

            reviews_data.append({
                "id": review_id,
                "author": r["author"],
                "rating": rating_val,
                "text": r["text"].replace("\n", " ").strip(),
                "date": r["date"]
            })

            if len(seen_ids) >= max_reviews:
                logger.info(f"Reached max reviews ({max_reviews}) while extracting.")
                break

        # logger.info(f"Scroll {scroll_num + 1}: total unique reviews so far = {len(seen_ids)}")

        if current_new < min_new_reviews:
            await page.evaluate(f"""() => {{
                const el = document.querySelector('{scrollable_selector}') 
                        || document.querySelector('{fallback_selector}');
                if (el) {{
                    el.scrollBy(0, -500);
                    el.scrollBy(0, 1500);
                }}
            }}""")
            await page.wait_for_timeout(400)
            stagnant_rounds += 1
        else:
            stagnant_rounds = 0

        if stagnant_rounds >= 2:
            logger.info("No new reviews detected after several scrolls.")
            break

    logger.info(f"Finished loading. Total unique reviews extracted: {len(reviews_data)}")
    return reviews_data

async def scrape_single_business_async(browser, restaurant):
    user_agent = random.choice(USER_AGENTS)
    proxy = random.choice(PROXIES)

    name = restaurant["displayName"]["text"]
    url = restaurant["googleMapsUri"]

    logger.info(f"Starting session for '{name}' with User-Agent: {user_agent}")

    context = await browser.new_context(user_agent=user_agent, java_script_enabled=True)
    await context.route("**/*", lambda route, request: (
        route.abort()
        if request.resource_type in ["image", "font", "media"]
        else route.continue_()
    ))
    page = await context.new_page()
    await page.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        await handle_consent_dialog(page)
        if not await navigate_to_reviews(page):
            return []
        reviews = await scroll_and_extract_reviews(page)
        return reviews
    except Exception as e:
        logger.error(f"Error scraping '{name}': {e}")
        return []
    finally:
        try:
            await page.close()
        except:
            pass
        try:
            await context.close()
        except:
            pass

async def run_scraper(businesses, concurrency=5):
    results = []
    sem = asyncio.Semaphore(concurrency)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        async def bound_scrape(business):
            async with sem:
                business_id = business["id"]
                name = business["displayName"]["text"]
                save_path = os.path.join(OUTPUT_DIR, f"reviews_{business_id}.parquet")

                # skip if file exists
                if os.path.exists(save_path):
                    logger.info(f"Skipping '{name}' - already scraped.")
                    return business, []

                reviews = await scrape_single_business_async(browser, business)
                return business, reviews

        tasks = [asyncio.create_task(bound_scrape(b)) for b in businesses]

        for completed_task in asyncio.as_completed(tasks):
            business, reviews = await completed_task
            name = business["displayName"]["text"]
            business_id = business["id"]
            for r in reviews:
                r["business"] = name

            save_to_parquet(reviews, f"reviews_{business_id}.parquet")
            results.extend(reviews)
    return results

def save_to_parquet(data, filename):
    if data:
        df = pd.DataFrame(data)
        df.to_parquet(f"{OUTPUT_PATH}/{filename}", index=False)
        logger.info(f"Saved {len(data)} reviews to {filename}")
    else:
        logger.warning("No reviews collected to save.")

def load_data_from_json(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

if __name__ == "__main__":
    businesses = []
    for filename in os.listdir(INPUT_DIR):

        try:
            data_object = load_data_from_json(f"{INPUT_DIR}/{filename}")
            businesses.append(data_object)
        except json.JSONDecodeError:
            print(f"Could not decode JSON from '{filename}'. Skipping file.")
            continue
    results = asyncio.run(run_scraper(businesses, concurrency=10))
