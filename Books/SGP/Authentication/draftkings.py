import asyncio
import hashlib
import sys
import requests
from camoufox.async_api import AsyncCamoufox

from Redis.redis_manager import RedisAsyncManager

HEADLESS = "virtual" if sys.platform.startswith("linux") else False
URL = "https://myaccount.draftkings.com/auth/login"
COUNT = 2
PAGES = 2

cookies_list = []


async def block(route):
    req = route.request
    if req.resource_type in ("image", "media", "font", "stylesheet"):
        return await route.abort()
    if "draftkings.com" not in req.url:
        return await route.abort()
    await route.continue_()


async def worker(browser):
    context = await browser.new_context()
    await context.route("**/*", block)
    page = await context.new_page()

    while len(cookies_list) < COUNT:
        await context.clear_cookies()
        try:
            await page.goto(URL, wait_until="commit", timeout=15000)
        except Exception as e:
            print(f"goto failed: {e.__class__.__name__}, retrying in 5s")
            await asyncio.sleep(5)
            continue

        for i in range(50):
            await page.mouse.move(200 + i * 7, 300 + i * 3)
            await page.wait_for_timeout(100)
            cookies = await context.cookies()
            abck = next((c["value"] for c in cookies if c["name"] == "_abck"), "")
            if "~0~" in abck:
                if len(cookies_list) < COUNT:
                    ua = await page.evaluate("navigator.userAgent")
                    cookie_str = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
                    cookies_list.append({"cookie_str": cookie_str, "ua": ua})

                    print(f"got {len(cookies_list)}")
                break

    await context.close()

def cookie_id(c):
    return hashlib.md5(c["cookie_str"].encode()).hexdigest()[:12]

async def main():
    redis_manager = RedisAsyncManager(database=1)
    # prev_cookies = await redis_manager.get_data("draftking_cookies") or []

    async with AsyncCamoufox(headless=HEADLESS, block_images=True, i_know_what_im_doing=True) as browser:
        await asyncio.gather(*(worker(browser) for _ in range(PAGES)))
        for c in cookies_list:
            await redis_manager.store_data(
                data_to_store=c,
                key_name=f"draftking_cookie:{cookie_id(c)}",
                key_expiration=3600,
            )

        # if cookies_list:
        #     combined_cookies = [*prev_cookies, *cookies_list]
        #     redis_manager = RedisAsyncManager(database=1)
        #
        #     await redis_manager.store_data(
        #         data_to_store=combined_cookies,
        #         key_name="draftking_cookies",
        #         key_expiration=3600
        #     )


if __name__ == "__main__":
    asyncio.run(main())




