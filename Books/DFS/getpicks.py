import re
from LoggingHelper.logging_helper import insert_log, ErrorTypes
from Books.Bases.dfs_base import DFSBookBase
from Settings.Models.dfs_models import DFSStats, OptionalStatInformation
from Settings.Models.base_models import GameData, TeamData
from curl_cffi import AsyncSession as CurlAsyncSession
import asyncio

class GetPicks(DFSBookBase):
    def __init__(self):
        super().__init__(book_name="getpicks")

    async def get_markets(self, session: CurlAsyncSession, sport_id: str):
        api_data = await self.api_caller(
            session=session,
            url=self.book_data.url.get("market_url"),
            method=self.book_data.method,
            headers=self.book_data.headers,
            params={
                "sport_ids": sport_id,
                "limit": 9999,
            }
        )

        if not api_data:
            return None

        game_data_list = []

        for game in api_data.get("player_market_cards", []):
            league = game.get("league", {}).get("title")

            is_game = game.get("opponent_team")

            if is_game:
                team_data = TeamData(
                    team_a=game.get("player_team", {}).get("title"),
                    team_a_abbreviation=game.get("player_team", {}).get("abbreviation"),
                    team_b=game.get("opponent_team", {}).get("title"),
                    team_b_abbreviation=game.get("opponent_team", {}).get("abbreviation"),
                )
            else:
                team_data = TeamData(
                    team_a=game.get("player", {}).get("name"),
                    team_a_abbreviation=None,
                    team_b=game.get("opponent_player", {}).get("name"),
                    team_b_abbreviation=None
                )

            sport_key = game.get("sport_key", '').lower()
            raw_stat_type = game.get("stat_type", '').lower()

            if not raw_stat_type:
                continue

            stat_type = raw_stat_type.replace(sport_key, '').replace("-", ' ')

            outcomes = [
                ("over", game.get("over_outcome")),
                ("under", game.get("under_outcome")),
            ]

            game_data_list.append(GameData(
                league=league,
                start_date=game.get("event", {}).get("commence_date"),
                game_key_items=[team_data.team_a, team_data.team_b],
                team_data=team_data,
                solo_game=True if not is_game else False,
                odds=[
                    DFSStats(
                        league=league,
                        player_name=game.get("player", {}).get("name"),
                        player_team=team_data.team_a,
                        stat_type=stat_type.strip(),
                        regular_line=False if game.get("is_alt_line", False) else True,
                        line=outcome.get("line"),
                        bet_type=side,
                        future=False
                    )

                    for side, outcome in outcomes
                    if outcome
                ]
            ))

        return game_data_list

    async def run_book(self) -> list | None:
        async with CurlAsyncSession(impersonate=self.impersonate) as session:
            api_data = await self.api_caller(
                session=session,
                url=self.book_data.url.get("league_url"),
                method=self.book_data.method,
                headers=self.book_data.headers,
            )

            if not api_data:
                insert_log(
                    book_name=self.book_data.title,
                    error_type=ErrorTypes.API_NO_DATA,
                    error_message="No API league data found"
                )
                return None

            league_data = {
                data.get("title", ""): data.get("sport_id")
                for data in api_data.get("leagues", [])
            }

            market_callable = [
                self.get_markets(session=session, sport_id=sport_id)
                for sport_id in league_data.values()
            ]

            market_results = await asyncio.gather(*market_callable)

            events = {}

            for market in market_results:
                if market:
                    for game_data in market:
                        self.add_to_events(events, game_data, GameData)

            get_picks_data = list(events.values())

            if not get_picks_data:
                insert_log(
                    book_name=self.book_data.title,
                    error_type=ErrorTypes.NO_EXTRACTION_DATA,
                    error_message="No event data found"
                )
                return None

            await self.store_data(
                data_to_store=get_picks_data,
                key_name=self.book_data.name,
                wrapped_data=True,
            )

            await self.flush_unmapped()
            return get_picks_data

if __name__ == "__main__":
    get_picks = GetPicks()
    asyncio.run(get_picks.run_book())