import asyncio
import json
import random
import time

from curl_cffi import AsyncSession as CurlAsyncSession
from Books.Bases.sgp_base import SGPBookBase

class DraftkingsSGP(SGPBookBase):
    def __init__(self, sgp_data: dict, **kwargs):
        super().__init__(category="SGP", book_name="draftkings", sgp_data=sgp_data, **kwargs)

    @SGPBookBase.ensure_link_data
    async def run_book(self, session) -> dict | None:
        selections = [
            { "id": link.get("outcome_id") }
            for link in self.link_data
        ]

        length_of_bet = len(self.link_data)

        keys = await self.auth_redis_manager.redis_client.keys("draftking_cookie:*")

        random.shuffle(keys)

        for key in keys:
            cookie = await self.auth_redis_manager.get_data(key)
            print(cookie)
            if not cookie:
                continue

            if cookie.get("cooldown_until", 0) > time.time():
                continue

            cookie_str = cookie.get("cookie_str")
            ua = cookie.get("ua")

            api_data = await self.api_caller(
                session=session,
                default_headers=False,
                url=self.book_data.url.get("main_url"),
                method="POST",
                headers={
                    # **self.book_data.headers,
                    'Accept': 'application/json',
                    'Accept-Language': 'en-US,en;q=0.9',
                    'Accept-Encoding': 'gzip, deflate, br, zstd',
                    'Referer': 'https://sportsbook.draftkings.com/',
                    'Content-Type': 'application/json',
                    'ClientType': 'Website',
                    'X-Client-Name': 'web',
                    'X-Client-Version': '2648.4.1',
                    'X-Client-Feature': 'betslip',
                    'X-Client-Widget-Name': 'betslip',
                    'X-Client-Widget-Version': '2645.5.2',
                    # 'X-Request-Client-Timestamp': '1796258597193',
                    'X-Client-Page': 'league',
                    'X-Api-Features': '{"EnableFullSGPDrivenFlow":true}',
                    'Origin': 'https://sportsbook.draftkings.com',
                    'Connection': 'keep-alive',
                    'Sec-Fetch-Dest': 'empty',
                    'Sec-Fetch-Mode': 'cors',
                    'Sec-Fetch-Site': 'same-site',
                    'Priority': 'u=4',
                    "User-Agent": ua,
                    "Cookie": cookie_str,
                },
                json={
                    "oddsStyle": "american",
                    "selections": selections
                },
                return_failed_status=True,
            )

            if not api_data:
                return None


            if api_data.get("status_code") == 403:
                cookie["cooldown_until"] = time.time() + 1800
                await self.auth_redis_manager.redis_client.set(key, json.dumps(cookie), keepttl=True)
                continue

            if not api_data:
                return None

            number_of_selections = len(api_data.get("selections", []))
            if number_of_selections != length_of_bet:
                return None

            sgp_odds = next((
                bet.get("displayOdds", '')
                for bet in api_data.get("bets", [])
                if bet.get("type") == "YourBet"
            ), None)

            if sgp_odds:
                return DraftkingsSGP.return_odds(
                    american_odds=str(sgp_odds).replace("−", "-"),
                    decimal_odds=None
                )

            # if api_data and isinstance(api_data, dict):
            #     if not api_data.get("combinabilityRestrictions"):
            #         sgp_odds_list = api_data.get("bets", [])
            #
            #         if isinstance(sgp_odds_list, list):
            #             sgp_bet = next((bet for bet in sgp_odds_list if len(bet.get("selectionsMapped")) == length_of_bet), None)
            #
            #             odds = sgp_bet.get("displayOdds")
            #
            #             if not odds:
            #                 return None
            #
            #             if sgp_bet:
            #                 return DraftkingsSGP.return_odds(
            #                     american_odds=str(odds).replace("−", "-"),
            #                     decimal_odds=None
            #                 )
            #
            #     return None

        return None

if __name__ == "__main__":
    async def main():
        async with CurlAsyncSession(impersonate="firefox133") as session:
            sgp_data = {
                'book_name': 'draftkings',
                'links': [
                    "https://sportsbook.draftkings.com/event/ny-knicks-%2540-den-nuggets/35281194?outcomes=0QA401304772%232423471114_13L42648Q1-1659398539Q20",
                    "https://sportsbook.draftkings.com/event/ny-knicks-%2540-den-nuggets/35281194?outcomes=0HC87890340N950_3"
                ]
            }

            book = DraftkingsSGP(sgp_data=sgp_data)
            data = await book.run_book(session=session)
            print(data)

    asyncio.run(main())