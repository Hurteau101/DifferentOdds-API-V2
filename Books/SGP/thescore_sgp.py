import asyncio
import re
from Books.Bases.sgp_base import SGPBookBase
from curl_cffi import AsyncSession as CurlAsyncSession

class ThescoreSGP(SGPBookBase):
    def __init__(self, sgp_data: dict, **kwargs):
        super().__init__(category="SGP", book_name="thescore", sgp_data=sgp_data, **kwargs)

    # Don't reuse session.
    async def run_book(self, session=None):
        link_data = self._custom_link_extract(self.links)

        if not link_data:
            return None

        async with CurlAsyncSession(impersonate="chrome") as session:
            await session.get("https://sportsbook.thescore.bet/")
            token = await self._get_anonymous_token()
            if not token:
                return None

            auth_header = {
                "x-anonymous-authorization": token,
            }

            betslip = await self._load_bet_slip(link_data, auth_header)

            if not betslip:
                return None

            return self._get_sgp_odds(betslip, len(link_data))

    async def _load_bet_slip(self, link_data: list, auth_header: dict) -> dict | None:
        """
        Add each bet once, all through the same URL and headers, since theScore uses mutable state.
        Returns the betslip from the last add, which should contain every selection.
        """
        betslip = None

        for index, link in enumerate(link_data, start=1):
            if index > 1:
                await asyncio.sleep(1)

            betslip = await self._add_selection(link, auth_header)
            if not betslip:
                return None

        return betslip

    async def _add_selection(self, link: dict, auth_header: dict) -> dict | None:
        payload = {
            "operationName": "BetslipAddMarketSelection",
            "variables": {
                "isSubscription": False,
                "input": {
                    "selectionId": link["selection_id"],
                    "odds": {
                        "denominatorLong": str(link["odds_denominator"]),
                        "numeratorLong": str(link["odds_numerator"])
                    },
                    "selectionOrigin": None
                },
                "oddsFormat": "AMERICAN",
                "includeOddsTrend": True
            },
            "extensions": {
                "persistedQuery": {
                    "version": 1,
                    "sha256Hash": "11b043d75b61c332daff19bff740fb035a524d6d0fe9d12debc729c667633b61"
                }
            }
        }

        api_data = await self.api_caller(
            use_proxy=True,
            url=self.book_data.url.get("sgp_url"),
            method="POST",
            headers={
                **self.book_data.headers,
                **auth_header,
            },
            json=payload
        )

        if not api_data:
            print("Add failed, empty response:", link["selection_id"])
            return None

        betslip = (api_data.get("data") or {}).get("betslipAddMarketSelection") or {}
        errors = api_data.get("errors") or betslip.get("errors")

        if errors or not betslip:
            print("Add failed:", link["selection_id"], errors or api_data)
            return None

        return betslip

    def _get_sgp_odds(self, betslip: dict, length_of_links: int) -> dict | None:
        if length_of_links != int(betslip.get("numberOfSelections") or 0):
            return None

        odds = next((
            draft_bet.get("totalOdds", {}).get("formattedOdds")
            for draft_bet in (betslip.get("parlay") or {}).get("draftBets") or []
            if draft_bet.get("isParlayPlusEligible", False)
        ), None)

        return ThescoreSGP.return_odds(american_odds=odds, decimal_odds=None) if odds else None

    async def _get_anonymous_token(self) -> str | None:
        api_data = await self.api_caller(
            use_proxy=True,
            url=self.book_data.url.get("anonymous_token_url"),
            method="GET",
            headers=self.book_data.headers,
        )

        if api_data and api_data.get("data"):
            anonymous_token = api_data.get("data", {}).get("startup", {}).get("anonymousToken")
            return f"Bearer {anonymous_token}"

        return None


    def _custom_link_extract(self, link_list: list) -> list | None:
        """
        Extracts the denominator, numerator, and selection ID from sportsbook links.
        :param link_list: List of sportsbook links.
        :return: Extracted link data.
        """
        link_data = []

        if not link_list:
            return None

        for link in link_list:
            odds_denominator = re.search(r"odds_denominator\[0\]=(\d+)", link)
            odds_numerator = re.search(r"odds_numerator\[0\]=(\d+)", link)
            selection_id = re.search(r"market_selection_id\[0\]=([^&]+)", link)

            if odds_denominator and odds_numerator and selection_id:
                link_data.append({
                    "odds_numerator": int(odds_numerator.group(1)),
                    "odds_denominator": int(odds_denominator.group(1)),
                    "selection_id": selection_id.group(1),
                })

        return link_data if link_data else None


if __name__ == "__main__":
    async def main():
        async with CurlAsyncSession(impersonate="safari15_5") as session:
            sgp_data = {'book_name': 'thescore', 'links': [
                "https://sportsbook.thescore.bet/sport/basketball/organization/united-states/competition/nba/event/24c8e9db-2571-4065-96c2-35c917d7b427?market_selection_id[0]=876077a8-0ea4-4e4c-82e2-702f1c2e8dbc&odds_numerator[0]=23&odds_denominator[0]=13",
                "https://sportsbook.thescore.bet/sport/basketball/organization/united-states/competition/nba/event/24c8e9db-2571-4065-96c2-35c917d7b427?market_selection_id[0]=c68e5aea-bd39-4093-b116-0507fdb2f4e1&odds_numerator[0]=31&odds_denominator[0]=21"
            ]}

            book = ThescoreSGP(sgp_data=sgp_data)
            data = await book.run_book(session=session)
            print(data)

    asyncio.run(main())