import os
import sys
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from camoufox.async_api import AsyncCamoufox
from Books.Bases.auth_base import AuthBase
from LoggingHelper.logging_helper import insert_log, ErrorTypes
from Utils.request_caller import PredefinedProxy
from loguru import logger


class OneBVAuth(AuthBase):
    def __init__(self):
        super().__init__(book_name="1bv", category="sportsbooks")

    async def run_auth(self) -> bool:
        onebv_username = os.getenv("1BV_USERNAME")
        one_bv_password = os.getenv("1BV_PASSWORD")

        proxy_list = PredefinedProxy.PROXY_CHEAP_RESIDENTIAL_PROXIES.value

        if not onebv_username or not one_bv_password:
            raise ValueError("1BV_USERNAME and 1BV_PASSWORD must be set.")

        for proxy in proxy_list:
            proxy_parts = self.split_colon_at_proxy(proxy)

            if not proxy_parts:
                continue

            username, password, ip, port = proxy_parts

            try:
                async with AsyncCamoufox(
                        headless="virtual" if sys.platform.startswith("linux") else False,
                        geoip=True,
                        proxy={
                            "server": f"http://{ip}:{port}",
                            "username": username,
                            "password": password
                        }
                ) as browser:
                    context = await browser.new_context()
                    page = await context.new_page()

                    await page.goto("https://everygame247.com/", wait_until="networkidle", timeout=20000)

                    for attempt in range(2):
                        if attempt:
                            logger.warning(f"Captcha didn't load on {ip}:{port}, refreshing once.")
                            await page.reload(wait_until="networkidle", timeout=20000)

                        await page.fill("input[name='UserName']", onebv_username)
                        await page.fill("input[name='Password']", one_bv_password)
                        await page.locator("xpath=/html/body/div[2]/div/div[2]/div/div[2]/form/button").click()

                        try:
                            await page.wait_for_function(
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
                                }""",
                                timeout=60000,
                            )
                            break
                        except PlaywrightTimeoutError:
                            if attempt:
                                raise

                    await asyncio.sleep(0.5)

                    async with page.expect_response(
                            lambda r: "https://everygame247.com/Actions/api/Login/PlayerSession" in r.url,
                            timeout=30000) as resp_info:
                        await page.locator(
                            'xpath=/html/body/div/div/div/form/div/div/div/div/div[3]/div/button').click()

                    response = await resp_info.value

                    data = await response.json()

                    if not data:
                        continue

                    player_token = data.get("PlayerToken")

                    if not player_token:
                        continue

                    await self.store_data(key_name=self.auth_id_name, data_to_store=player_token,
                                          expiration_time=self.pre_calculated_redis_expiration)
                    return True

            except Exception as e:
                logger.error(f"Proxy {ip}:{port} failed: {e}, trying next.")
                continue

        insert_log(
            book_name=self.book_data.title,
            error_type=ErrorTypes.AUTH,
            error_message="All proxies failed, could not extract auth"
        )

        return False

if __name__ == "__main__":
    import asyncio
    onebv = OneBVAuth()
    asyncio.run(onebv.run_auth())
