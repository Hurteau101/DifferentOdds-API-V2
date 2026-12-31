# # import os
# # import sys
# # from playwright.async_api import TimeoutError as PlaywrightTimeoutError
# # from camoufox.async_api import AsyncCamoufox
# # from Books.Bases.auth_base import AuthBase
# # from LoggingHelper.logging_helper import insert_log, ErrorTypes
# # from Utils.request_caller import PredefinedProxy
# # from loguru import logger
# # import asyncio
# #
# # class OneBVAuth(AuthBase):
# #     def __init__(self):
# #         super().__init__(book_name="1bv", category="sportsbooks")
# #
# #     async def run_auth(self) -> bool:
# #         onebv_username = os.getenv("1BV_USERNAME")
# #         one_bv_password = os.getenv("1BV_PASSWORD")
# #
# #         proxy_list = PredefinedProxy.PROXY_CHEAP_RESIDENTIAL_PROXIES.value
# #
# #         if not onebv_username or not one_bv_password:
# #             raise ValueError("1BV_USERNAME and 1BV_PASSWORD must be set.")
# #
# #         for proxy in proxy_list:
# #             proxy_parts = self.split_colon_at_proxy(proxy)
# #
# #             if not proxy_parts:
# #                 continue
# #
# #             username, password, ip, port = proxy_parts
# #
# #             try:
# #                 async with AsyncCamoufox(
# #                     headless="virtual" if sys.platform.startswith("linux") else False,
# #                     geoip=True,
# #                     humanize=True,
# #                     os="windows",
# #                     proxy={
# #                         "server": f"http://{ip}:{port}",
# #                         "username": username,
# #                         "password": password
# #                     }
# #                 ) as browser:
# #                     context = await browser.new_context()
# #                     page = await context.new_page()
# #
# #                     for attempt in range(2):
# #                         if attempt:
# #                             logger.warning(f"Captcha didn't load on {ip}:{port}, refreshing once.")
# #
# #                         await page.goto("https://everygame247.com/", wait_until="domcontentloaded", timeout=20000)
# #                         await page.fill("input[name='UserName']", onebv_username)
# #                         await page.fill("input[name='Password']", one_bv_password)
# #                         await page.locator("xpath=/html/body/div[2]/div/div[2]/div/div[2]/form/button").click()
# #
# #                         try:
# #                             await page.wait_for_function(
# #                                 """() => {
# #                                     const selectors = [
# #                                         "input[name='cf-turnstile-response']",
# #                                         "textarea[name='g-recaptcha-response']",
# #                                         "textarea[name='h-captcha-response']"
# #                                     ];
# #                                     return selectors.some(sel => {
# #                                         const el = document.querySelector(sel);
# #                                         return el && el.value && el.value.trim().length > 0;
# #                                     });
# #                                 }""",
# #                                 timeout=60000,
# #                             )
# #                             break
# #                         except PlaywrightTimeoutError:
# #                             if attempt:
# #                                 raise  # caught by the outer except -> next proxy
# #
# #                     await asyncio.sleep(0.5)
# #
# #                     async with page.expect_response(lambda r: "https://everygame247.com/Actions/api/Login/PlayerSession" in r.url,
# #                                                     timeout=30000) as resp_info:
# #                         await page.locator(
# #                             'xpath=/html/body/div/div/div/form/div/div/div/div/div[3]/div/button').click()
# #
# #                     response = await resp_info.value
# #
# #                     data = await response.json()
# #
# #                     if not data:
# #                         continue
# #
# #                     player_token = data.get("PlayerToken")
# #
# #                     if not player_token:
# #                         continue
# #
# #                     await self.store_data(key_name=self.auth_id_name, data_to_store=player_token, expiration_time=self.pre_calculated_redis_expiration)
# #                     return True
# #
# #             except Exception as e:
# #                 logger.error(f"Proxy {ip}:{port} failed: {e}, trying next.")
# #                 continue
# #
# #         insert_log(
# #             book_name=self.book_data.title,
# #             error_type=ErrorTypes.AUTH,
# #             error_message="All proxies failed, could not extract auth"
# #         )
# #
# #         return False
# #
# # if __name__ == "__main__":
# #     import asyncio
# #     onebv = OneBVAuth()
# #     asyncio.run(onebv.run_auth())
#
#
# import os
# import sys
# import asyncio
# from playwright.async_api import TimeoutError as PlaywrightTimeoutError
# from camoucat.async_api import AsyncCamoucat
# from camoucat.fingerprints import Screen
# from Books.Bases.auth_base import AuthBase
# from LoggingHelper.logging_helper import insert_log, ErrorTypes
# from Utils.request_caller import PredefinedProxy
# from loguru import logger
#
#
# class OneBVAuth(AuthBase):
#     def __init__(self):
#         super().__init__(book_name="1bv", category="sportsbooks")
#
#     async def _wait_for_turnstile(self, page, max_checks: int = 18, interval: float = 1.5) -> bool:
#         """Polls for a solved Turnstile token and clicks the Turnstile checkbox if visible."""
#         for check in range(max_checks):
#             has_token = await page.evaluate(
#                 """() => {
#                     const selectors = [
#                         "input[name='cf-turnstile-response']",
#                         "textarea[name='g-recaptcha-response']",
#                         "textarea[name='h-captcha-response']"
#                     ];
#                     return selectors.some(sel => {
#                         const el = document.querySelector(sel);
#                         return el && el.value && el.value.trim().length > 0;
#                     });
#                 }"""
#             )
#             if has_token:
#                 return True
#
#             if check % 3 == 1:
#                 turnstile_iframe = page.locator("iframe[src*='https://cloudflare.com']").first
#                 try:
#                     if await turnstile_iframe.is_visible():
#                         box = await turnstile_iframe.bounding_box()
#                         if box and box["width"] > 0 and box["height"] > 0:
#                             await page.mouse.click(box["x"] + 30, box["y"] + (box["height"] / 2))
#                 except Exception:
#                     pass
#
#             await asyncio.sleep(interval)
#
#         return False
#
#     async def run_auth(self) -> bool:
#         onebv_username = os.getenv("1BV_USERNAME")
#         one_bv_password = os.getenv("1BV_PASSWORD")
#
#         if not onebv_username or not one_bv_password:
#             raise ValueError("1BV_USERNAME and 1BV_PASSWORD must be set.")
#
#         is_linux = sys.platform.startswith("linux")
#         if is_linux and not os.environ.get("DISPLAY"):
#             # Update ":99" if your xvfb.service uses a different display (e.g. ":0")
#             os.environ["DISPLAY"] = ":99"
#
#         proxy_list = PredefinedProxy.PROXY_CHEAP_RESIDENTIAL_PROXIES.value
#
#         for proxy in proxy_list:
#             proxy_parts = self.split_colon_at_proxy(proxy)
#             if not proxy_parts:
#                 continue
#
#             username, password, ip, port = proxy_parts
#
#             try:
#                 async with AsyncCamoucat(
#                     headless=False,
#                     geoip=True,
#                     humanize=True,
#                     os="linux" if is_linux else "windows",
#                     screen=Screen(max_width=1920, max_height=1080),
#                     i_know_what_im_doing=True,
#                     proxy={
#                         "server": f"http://{ip}:{port}",
#                         "username": username,
#                         "password": password,
#                     },
#                 ) as browser:
#                     page = await browser.new_page()
#
#                     solved = False
#                     for attempt in range(2):
#                         if attempt:
#                             logger.warning(f"Captcha didn't load on {ip}:{port}, refreshing once.")
#
#                         await page.goto("https://everygame247.com", wait_until="domcontentloaded", timeout=25000)
#                         await page.fill("input[name='UserName']", onebv_username)
#                         await page.fill("input[name='Password']", one_bv_password)
#                         await page.locator("xpath=/html/body/div[2]/div/div[2]/div/div[2]/form/button").click()
#
#                         if await self._wait_for_turnstile(page):
#                             solved = True
#                             break
#
#                     if not solved:
#                         screenshot_path = f"/tmp/1bv_fail_{ip}.png"
#                         await page.screenshot(path=screenshot_path, full_page=True)
#                         title = await page.title()
#                         raise PlaywrightTimeoutError(
#                             f"Turnstile did not resolve on {ip}:{port} | title='{title}' | url='{page.url}' | saved {screenshot_path}"
#                         )
#
#                     await asyncio.sleep(0.5)
#
#                     async with page.expect_response(
#                         lambda r: "Actions/api/Login/PlayerSession" in r.url and r.status == 200,
#                         timeout=30000,
#                     ) as resp_info:
#                         await page.locator(
#                             "xpath=/html/body/div/div/div/form/div/div/div/div/div[3]/div/button"
#                         ).click()
#
#                     response = await resp_info.value
#                     data = await response.json()
#
#                     if not data:
#                         logger.warning(f"Empty PlayerSession response on {ip}:{port}")
#                         continue
#
#                     player_token = data.get("PlayerToken")
#                     if not player_token:
#                         logger.warning(f"No PlayerToken found in response on {ip}:{port}")
#                         continue
#
#                     await self.store_data(
#                         key_name=self.auth_id_name,
#                         data_to_store=player_token,
#                         expiration_time=self.pre_calculated_redis_expiration,
#                     )
#                     logger.info(f"Successfully extracted PlayerToken via {ip}:{port}")
#                     return True
#
#             except Exception as e:
#                 logger.error(f"Proxy {ip}:{port} failed: {e}, trying next.")
#                 continue
#
#         insert_log(
#             book_name=self.book_data.title,
#             error_type=ErrorTypes.AUTH,
#             error_message="All proxies failed, could not extract auth",
#         )
#         return False
#
#
# if __name__ == "__main__":
#     onebv = OneBVAuth()
#     asyncio.run(onebv.run_auth())


import os
import sys
import asyncio
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from camoucat.async_api import AsyncCamoucat
from camoucat.fingerprints import Screen
from Books.Bases.auth_base import AuthBase
from LoggingHelper.logging_helper import insert_log, ErrorTypes
from Utils.request_caller import PredefinedProxy
from loguru import logger


class OneBVAuth(AuthBase):
    def __init__(self):
        super().__init__(book_name="1bv", category="sportsbooks")

    async def _wait_for_turnstile(self, page, max_checks: int = 18, interval: float = 1.5) -> bool:
        """Polls for a solved Turnstile token and clicks the Turnstile checkbox if visible."""
        for check in range(max_checks):
            has_token = await page.evaluate(
                """() => {
                    const selectors = [
                        "input[name='cf-turnstile-response']",
                        "textarea[name='g-recaptcha-response']",
                        "textarea[name='h-captcha-response']"
                    ];
                    return selectors.some(sel => {
                        const el = document.querySelector(sel);
                        return el && el.value && el.value.trim().length > 0;
                    });
                }"""
            )
            if has_token:
                return True

            if check % 3 == 1:
                turnstile_iframe = page.locator("iframe[src*='https://cloudflare.com']").first
                try:
                    if await turnstile_iframe.is_visible():
                        box = await turnstile_iframe.bounding_box()
                        if box and box["width"] > 0 and box["height"] > 0:
                            await page.mouse.click(box["x"] + 30, box["y"] + (box["height"] / 2))
                except Exception:
                    pass

            await asyncio.sleep(interval)

        return False

    async def run_auth(self) -> bool:
        onebv_username = os.getenv("1BV_USERNAME")
        one_bv_password = os.getenv("1BV_PASSWORD")

        if not onebv_username or not one_bv_password:
            raise ValueError("1BV_USERNAME and 1BV_PASSWORD must be set.")

        is_linux = sys.platform.startswith("linux")
        if is_linux and not os.environ.get("DISPLAY"):
            # Update ":99" if your xvfb.service uses a different display (e.g. ":0")
            os.environ["DISPLAY"] = ":99"

        proxy_list = PredefinedProxy.PROXY_CHEAP_RESIDENTIAL_PROXIES.value

        for proxy in proxy_list:
            proxy_parts = self.split_colon_at_proxy(proxy)
            if not proxy_parts:
                continue

            username, password, ip, port = proxy_parts

            try:
                async with AsyncCamoucat(
                    headless=False,
                    geoip=True,
                    humanize=True,
                    os="linux" if is_linux else "windows",
                    screen=Screen(max_width=1920, max_height=1080),
                    i_know_what_im_doing=True,
                    proxy={
                        "server": f"http://{ip}:{port}",
                        "username": username,
                        "password": password,
                    },
                ) as browser:
                    page = await browser.new_page()

                    solved = False
                    for attempt in range(2):
                        if attempt:
                            logger.warning(f"Captcha didn't load on {ip}:{port}, refreshing once.")

                        await page.goto("https://everygame247.com", wait_until="domcontentloaded", timeout=25000)
                        await page.fill("input[name='UserName']", onebv_username)
                        await page.fill("input[name='Password']", one_bv_password)
                        await page.locator("xpath=/html/body/div[2]/div/div[2]/div/div[2]/form/button").click()

                        if await self._wait_for_turnstile(page):
                            solved = True
                            break

                    if not solved:
                        screenshot_path = f"/tmp/1bv_fail_{ip}.png"
                        await page.screenshot(path=screenshot_path, full_page=True)
                        title = await page.title()
                        raise PlaywrightTimeoutError(
                            f"Turnstile did not resolve on {ip}:{port} | title='{title}' | url='{page.url}' | saved {screenshot_path}"
                        )

                    await asyncio.sleep(0.5)

                    async with page.expect_response(
                        lambda r: "Actions/api/Login/PlayerSession" in r.url and r.status == 200,
                        timeout=30000,
                    ) as resp_info:
                        await page.locator(
                            "xpath=/html/body/div/div/div/form/div/div/div/div/div[3]/div/button"
                        ).click()

                    response = await resp_info.value
                    data = await response.json()

                    if not data:
                        logger.warning(f"Empty PlayerSession response on {ip}:{port}")
                        continue

                    player_token = data.get("PlayerToken")
                    if not player_token:
                        logger.warning(f"No PlayerToken found in response on {ip}:{port}")
                        continue

                    await self.store_data(
                        key_name=self.auth_id_name,
                        data_to_store=player_token,
                        expiration_time=self.pre_calculated_redis_expiration,
                    )
                    logger.info(f"Successfully extracted PlayerToken via {ip}:{port}")
                    return True

            except Exception as e:
                logger.error(f"Proxy {ip}:{port} failed: {e}, trying next.")
                continue

        insert_log(
            book_name=self.book_data.title,
            error_type=ErrorTypes.AUTH,
            error_message="All proxies failed, could not extract auth",
        )
        return False


if __name__ == "__main__":
    onebv = OneBVAuth()
    asyncio.run(onebv.run_auth())
