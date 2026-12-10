import asyncio
import re
from LoggingHelper.logging_helper import insert_log, ErrorTypes
from Books.Bases.dfs_base import DFSBookBase
from Settings.Models.dfs_models import DFSStats, OptionalStatInformation, Discounts
from Settings.Models.base_models import GameData, TeamData
from curl_cffi import AsyncSession as CurlAsyncSession


class Parlayplay(DFSBookBase):
    SOLO_SPORTS = [
        "PGA",
        "EUROGOLF",
        "UFC",
        "DARTS"
    ]

    def __init__(self):
        super().__init__(book_name="parlayplay")

    def _season_checker(self, league: str, league_description: str) -> bool:
        if re.search("r(szn|season)", league, re.IGNORECASE):
            return True

        if not league_description:
            return False

        return True if league_description.lower() in ["szn", "season"] else False

    def _is_quarter_half_market(self, match_period: str):
        period_mapper = {
            "Q1": "1st quarter",
            "Q2": "2nd quarter",
            "Q3": "3rd quarter",
            "Q4": "4th quarter",
            "H1": "1st half",
            "H2": "2nd half",
        }

        if match_period in period_mapper:
            return True, period_mapper[match_period]

        return False, None

    def _extract_data(self, api_data: dict):
        match_details = api_data.get("match", {})
        league = match_details.get("league", {}).get("leagueNameShort")
        player_details = api_data.get("player", {})

        home_team = match_details.get("homeTeam", {}).get("teamname")
        away_team = match_details.get("awayTeam", {}).get("teamname")

        player_team = player_details.get("team", {}).get("teamname")
        full_name = player_details.get("fullName")

        if not home_team or not away_team:
            game_key_list = [player_team]
        else:
            game_key_list = [home_team, away_team]

        game_data = GameData(
            league=league,
            start_date=match_details.get("matchDate"),
            game_key_items=game_key_list,
            team_data=TeamData(
                team_a=home_team,
                team_b=away_team,
                team_a_abbreviation=match_details.get("homeTeam", {}).get("teamAbbreviation"),
                team_b_abbreviation=match_details.get("awayTeam", {}).get("teamAbbreviation"),
            ),
            solo_game=True if league in self.SOLO_SPORTS else False,
            odds=[]
        )

        for stat in api_data.get("stats", []):
            alt_lines = stat.get("altLines")
            base_market = alt_lines.get("market", "")

            for alt in alt_lines.get("values", []):
                over_price = alt.get("decimalPriceOver", 0.0)
                under_price = alt.get("decimalPriceUnder", 0.0)

                match_period = alt.get("matchPeriod")
                is_period, period_name = self._is_quarter_half_market(match_period)
                stat_type = f"{period_name} {base_market}" if is_period else base_market

                for price in [(over_price, "over"), (under_price, "under")]:
                    if price[0] == 0.0:
                        continue

                    game_data.odds.append(
                        DFSStats(
                            league=league,
                            player_name=full_name,
                            player_team=player_team,
                            stat_type=stat_type.replace("Player ", '').lower(),
                            future=False,  # Check if they offer SZN stats.
                            line=alt.get("selectionPoints"),
                            bet_type=price[1],
                            regular_line=True if price[0] == 1.77 else False,
                            discounts=Discounts(
                                discount_name="Promo",
                                discount_percentage=price[0]
                            ) if alt.get("isPromoLine") and price[1] == "over" else {},
                            optional_stats=OptionalStatInformation(
                                market_type=match_period,
                                multiplier=price[0],
                                boosted_payout=True if alt.get("originalDecimalPriceOver", False) else False

                            )
                        )
                    )

        return game_data

    async def run_book(self) -> list | None:
        async with CurlAsyncSession(impersonate=self.impersonate) as session:
            api_data = await self.api_caller(
                session=session,
                use_proxy=True,
                url=self.book_data.url.get("main_url"),
                method=self.book_data.method,
                headers=self.book_data.headers,
            )

            events = {}

            for result in api_data.get("players"):
                player_data = self._extract_data(result)
                if player_data:
                    self.add_to_events(events, player_data, GameData)

            parlay_data = list(events.values())

            if not parlay_data:
                insert_log(
                    book_name=self.book_data.title,
                    error_type=ErrorTypes.NO_EXTRACTION_DATA,
                    error_message="No data found"
                )
                return None

            await self.store_data(
                data_to_store=parlay_data,
                key_name=self.book_data.name,
                wrapped_data=True,
            )

            await self.flush_unmapped()
            return parlay_data


if __name__ == "__main__":
    ud = Parlayplay()
    asyncio.run(ud.run_book())