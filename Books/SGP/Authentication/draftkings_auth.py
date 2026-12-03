import random

from Books.Bases.auth_base import AuthBase
from LoggingHelper.logging_helper import insert_log, ErrorTypes
import asyncio
import hashlib
import sys
from camoufox.async_api import AsyncCamoufox

from Utils.request_caller import PredefinedProxy


class DraftkingsAuth(AuthBase):
    def __init__(self):
        self.cookie_list = []
        # self.count = 20
        # self.pages = 2
        self.iterations = 30
        self.proxies = PredefinedProxy.PROXY_CHEAP_RESIDENTIAL_PROXIES.value
        self.mode = "virtual" if sys.platform.startswith("linux") else False
        self.base_url = "https://myaccount.draftkings.com/auth/login"
        super().__init__(book_name="draftkings", category="sgp", precalculated_additional_time=0)

    async def block(self, route):
        req = route.request
        if req.resource_type in ("image", "media", "font", "stylesheet"):
            return await route.abort()
        if "draftkings.com" not in req.url:
            return await route.abort()
        await route.continue_()

    async def get_cookie(self, browser, proxy):
        creds, server = proxy.split("@")
        user, pw = creds.split(":")

        context = await browser.new_context(proxy={"server": f"http://{server}", "username": user, "password": pw})
        try:
            await context.route("**/*", self.block)
            page = await context.new_page()

            try:
                await page.goto(self.base_url, wait_until="commit", timeout=15000)
            except Exception as e:
                print(f"goto failed on {server}: {e.__class__.__name__}")
                return None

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
                        expiration_time=3600
                    )

                    return cookie_data

            print(f"no valid _abck on {server}")
            return None
        finally:
            await context.close()

    async def run_auth(self) -> bool:
        proxies = self.proxies[:]
        random.shuffle(proxies)

        async with AsyncCamoufox(headless=self.mode, block_images=True, i_know_what_im_doing=True) as browser:
            for i in range(self.iterations):
                proxy = proxies[i % len(proxies)]
                try:
                    cookie = await self.get_cookie(browser, proxy)
                except Exception as e:
                    print(f"iteration {i + 1} failed: {e}")
                    continue

                if cookie:
                    self.cookie_list.append(cookie)
                    print(f"got {len(self.cookie_list)}/{self.iterations}")

        # for cookie in self.cookie_list:
        #     await self.store_data(
        #         key_name=f"draftking_cookie:{self._cookie_id(cookie)}",
        #         data_to_store=cookie,
        #         expiration_time=3600
        #     )

        if not self.cookie_list:
            insert_log(
                book_name=self.book_data.title,
                error_type=ErrorTypes.AUTH,
                error_message="Could not extract any cookies"
            )
            return False

        return True

    # async def worker(self, browser, proxy):
    #     creds, server = proxy.split("@")
    #     user, pw = creds.split(":")
    #     context = await browser.new_context(proxy={"server": f"http://{server}", "username": user, "password": pw})
    #
    #     await context.route("**/*", self.block)
    #     page = await context.new_page()
    #     failures = 0
    #
    #     while len(self.cookie_list) < self.count:
    #         await context.clear_cookies()
    #         try:
    #             await page.goto(self.base_url, wait_until="commit", timeout=15000)
    #         except Exception as e:
    #             failures += 1
    #             print(f"goto failed: {e.__class__.__name__} ({failures}/5)")
    #             if failures >= 5:
    #                 break
    #             await asyncio.sleep(5 * failures)
    #             continue
    #
    #         for i in range(50):
    #             await page.mouse.move(200 + i * 7, 300 + i * 3)
    #             await page.wait_for_timeout(100)
    #             cookies = await context.cookies()
    #             abck = next((c["value"] for c in cookies if c["name"] == "_abck"), "")
    #             if "~0~" in abck:
    #                 if len(self.cookie_list) < self.count:
    #                     ua = await page.evaluate("navigator.userAgent")
    #                     cookie_str = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
    #                     self.cookie_list.append({"cookie_str": cookie_str, "ua": ua})
    #
    #                     print(f"got {len(self.cookie_list)}")
    #                 break
    #
    #     await context.close()
    #
    def _cookie_id(self, cookie):
        return hashlib.md5(cookie["cookie_str"].encode()).hexdigest()[:12]

    # async def run_auth(self) -> bool:
    #     proxies = self.proxies[:]
    #     random.shuffle(proxies)
    #
    #     def proxy_for(i):
    #         if not proxies:
    #             return None
    #         return proxies[i % len(proxies)]
    #
    #     async with AsyncCamoufox(headless=self.mode, block_images=True, i_know_what_im_doing=True) as browser:
    #         await asyncio.gather(*(self.worker(browser, proxy_for(i)) for i in range(self.pages)))
    #         for cookie in self.cookie_list:
    #             await self.store_data(
    #                 key_name=f"draftking_cookie:{self._cookie_id(cookie)}",
    #                 data_to_store=cookie,
    #                 expiration_time=3600
    #             )
    #
    #         if not self.cookie_list:
    #             insert_log(
    #                 book_name=self.book_data.title,
    #                 error_type=ErrorTypes.AUTH,
    #                 error_message="Could not extract any cookies"
    #             )
    #
    #             return False
    #
    #         return True

if __name__ == "__main__":
    dk_auth = DraftkingsAuth()
    asyncio.run(dk_auth.run_auth())