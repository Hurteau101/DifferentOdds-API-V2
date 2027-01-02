import datetime
import os
import random

import aiohttp
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from Books.Bases.auth_base import AuthBase
from LoggingHelper.logging_helper import insert_log, ErrorTypes
import asyncio
import hashlib
import sys
import re
from camoufox.async_api import AsyncCamoufox
from datetime import datetime, UTC

from Utils.request_caller import PredefinedProxy


class DraftkingsAuth(AuthBase):
    EMAIL_OTP_EMAIL = os.getenv("EMAIL_OTP_EMAIL")
    EMAIL_OTP_PASSWORD = os.getenv("EMAIL_OTP_PASSWORD")
    EMAIL_CLIENT_BASE_URL = "https://api.mail.tm"


    def __init__(self):
        super().__init__(book_name="draftkings", category="sgp", precalculated_additional_time=60)
        self.mode = "virtual" if sys.platform.startswith("linux") else False
        self.password = os.getenv("DRAFTKINGS_PASSWORD")
        self.one_cookie_found = False

        if self.password is None:
            raise KeyError("Password not set!")

    # async def block(self, route):
    #     req = route.request
    #     if req.resource_type in ("image", "media", "font", "stylesheet"):
    #         return await route.abort()
    #     if "draftkings.com" not in req.url:
    #         return await route.abort()
    #     await route.continue_()

    def _cookie_id(self, cookie):
        return hashlib.md5(cookie["cookie_str"].encode()).hexdigest()[:12]

    async def _extract_cookie(self, page, context) -> bool:
        for i in range(50):
            await page.mouse.move(200 + i * 7, 300 + i * 3)
            await page.wait_for_timeout(100)
            cookies = await context.cookies()
            abck = next((c["value"] for c in cookies if c["name"] == "_abck"), "")
            if "~0~" in abck:
                ua = await page.evaluate("navigator.userAgent")
                cookie_str = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
                cookie_data = {"cookie_str": cookie_str, "ua": ua}

                await self.store_data(
                    key_name=f"draftking_cookie:{self._cookie_id(cookie_data)}",
                    data_to_store=cookie_data,
                    expiration_time=600
                )

                return True

        return False

    async def _extract_otp(self):
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{DraftkingsAuth.EMAIL_CLIENT_BASE_URL}/token", json={"address": DraftkingsAuth.EMAIL_OTP_EMAIL,
                                                                                           "password": DraftkingsAuth.EMAIL_OTP_PASSWORD}) as response:
                token = (await response.json())["token"]

            headers = {"Authorization": f"Bearer {token}"}

            for _ in range(15):
                async with session.get(f"{DraftkingsAuth.EMAIL_CLIENT_BASE_URL}/messages", headers=headers) as r:
                    messages = (await r.json())["hydra:member"]

                unread = [message for message in messages if not message["seen"]]
                if unread:
                    msg_id = unread[0]["id"]
                    async with session.get(f"{DraftkingsAuth.EMAIL_CLIENT_BASE_URL}/messages/{msg_id}", headers=headers) as r:
                        msg = await r.json()

                    # Delete the message, so there is no conflict.
                    async with session.delete(f"{DraftkingsAuth.EMAIL_CLIENT_BASE_URL}/messages/{msg_id}", headers=headers):
                        pass

                    body = msg.get("text") or msg.get("html") or ""
                    if isinstance(body, list):  # mail.tm returns html as a list
                        body = " ".join(body)

                    match = re.search(
                        r'\b(\d{6})\b(?:\s|&nbsp;|<[^>]+>)*is\s+your\s+verification\s+code',
                        body,
                        re.IGNORECASE,
                    )
                    if match:
                        return match.group(1)

                await asyncio.sleep(2)

        return None

    async def refresh_page(self, page):
        header = page.locator(
            "xpath=/html/body/div[3]/div/header/div/div[5]/div[6]/a/div/div/span[2]"
        ).first

        for attempt in range(1, 4):
            try:
                await page.reload(wait_until="domcontentloaded", timeout=45_000)
                await header.wait_for(state="visible", timeout=30_000)
                return True
            except PlaywrightTimeoutError as e:
                print(f"Refresh attempt {attempt} failed at {page.url}: {e}")
                try:
                    await page.screenshot(path=f"refresh_fail_{attempt}.png", timeout=10_000)
                except Exception as screenshot_error:
                    print(f"Screenshot failed: {screenshot_error}")
                await asyncio.sleep(10 * attempt)

        return False

    async def browser_runner(self, browser, proxy, url):
        creds, server = proxy.split("@")
        user, pw = creds.split(":")

        context = await browser.new_context(proxy={"server": f"http://{server}", "username": user, "password": pw})

        # await context.route("**/*", self.block)
        page = await context.new_page()

        try:
            await page.goto(url, wait_until="commit", timeout=15000)

            await page.fill("input[id='login-username-input']", DraftkingsAuth.EMAIL_OTP_EMAIL)
            await page.fill("input[id='login-password-input']", self.password)

            await page.locator("#login-submit").click()

            try:
                await page.get_by_text("Verify it").first.wait_for(state="visible", timeout=30_000)
            except PlaywrightTimeoutError:
                print("No verification page, stopping")
                return None

            print("Verification page appeared")

            await page.locator(
                "xpath=/html/body/div[1]/section/div[2]/div/div/div/div/div/div/div[3]/button/div/div/div/div[1]").first.click(
                timeout=10_000)

            code = await self._extract_otp()

            await page.locator("#otc-input-0").click(timeout=30_000)
            await page.keyboard.type(code, delay=100)
            await page.wait_for_timeout(500)
            await page.keyboard.press("Enter")

            await asyncio.sleep(3)

            try:
                await page.locator(
                    "xpath=/html/body/div[1]/section/div[2]/div/div/div[1]/div/div[1]/div[1]/div").first.wait_for(
                    state="visible", timeout=30_000)
                print("Element appeared, redirecting")
            except PlaywrightTimeoutError:
                print("Not visible after 10 seconds")
                return None

            await page.goto("https://sportsbook.draftkings.com/", timeout=30_000)

            try:
                await page.locator(
                    "xpath=/html/body/div[3]/div/header/div/div[5]/div[6]/a/div/div/span[2]").first.wait_for(
                    state="visible", timeout=30_000)
            except PlaywrightTimeoutError:
                print("Header element not found, stopping")
                return None

            print("Header element is visible, logged in")

            try:
                cookie_count = 0

                while True:
                    cookie = await self._extract_cookie(page, context)

                    if not cookie:
                        return None

                    current_time = datetime.now(tz=UTC)
                    formatted_time = current_time.strftime("%m:%d:%y %H:%M")

                    print(f"[{cookie_count}] ->  Cookie Found: {cookie} @ {formatted_time}")
                    self.one_cookie_found = True
                    cookie_count += 1

                    if not await self.refresh_page(page):
                        print("Refresh failed, need a new page or login")
                        return None

                    # await page.reload()
                    # await asyncio.sleep(0.5)
            except Exception as e:
                print(f"Exception Happened {e}")
                return None

        except Exception as e:
            print(f"goto failed on {server}: {e.__class__.__name__}")
            return None
        finally:
            await context.close()

    async def run_auth(self):
        proxies = PredefinedProxy.PROXY_CHEAP_RESIDENTIAL_PROXIES.value

        if not proxies:
            return False

        async with AsyncCamoufox(
                # headless=self.mode, block_images=True, i_know_what_im_doing=True
                headless=self.mode, i_know_what_im_doing=True, firefox_user_prefs={
                    "geo.prompt.testing": True,
                    "geo.prompt.testing.allow": True,
                },
        ) as browser:
            while True:
                random.shuffle(proxies)

                for proxy in proxies:
                    print(f"-> Running Proxy: {proxy}")

                    await self.browser_runner(browser, proxy, url="https://myaccount.draftkings.com/auth/login")


                if not self.one_cookie_found:
                    insert_log(
                        book_name=self.book_data.title,
                        error_type=ErrorTypes.AUTH,
                        error_message="Could not extract any cookies"
                    )
                    return None


if __name__ == "__main__":
    dk_auth = DraftkingsAuth()
    asyncio.run(dk_auth.run_auth())