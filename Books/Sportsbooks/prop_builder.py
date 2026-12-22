import asyncio
import math
import uuid
import time
from Books.Bases.sportsbook_base import SportsbooksBookBase
from curl_cffi import AsyncSession as CurlAsyncSession
from Settings.Models.base_models import GameData, OddsFormat, TeamData
from Settings.Models.sportsbooks_models import SportsbookStats
from Utils.helpers import decimal_to_american


class PropBuilder(SportsbooksBookBase):
    ACCEPTED_LEAGUES = {
        "nfl": ["ou", "gfm"],
        "ncaafb": ["gfm", "ou"],
        "nba": ["gfm", "ou"],
        "nhl": ["gfm", "ou"],
        "ncaamb": ["gfm", "ou"],
    }

    def __init__(self):
        super().__init__(book_name="prop_builder")

    async def endpoint_extractor(self, session: CurlAsyncSession, endpoint_key: str, **kwargs):
        mapper = {
            "gfm": self._get_gfm,
            "ou": self._get_ou,
        }

        if endpoint_key not in mapper:
            return None

        return await mapper[endpoint_key](session=session, **kwargs)

    async def _get_ou(self, session: CurlAsyncSession, **kwargs):
        async def market_caller(stat_type: str, game_id: int):
            return await self.api_caller(
                session=session,
                url=f"{self.book_data.url.get('base_market_url')}/dfm/marketsByOu",
                method=self.book_data.method,
                headers={
                    **self.book_data.headers,
                    **await self.security_token(session=session),
                },
                params={
                    "sb": "betus",
                    "gameId": game_id,
                    "statistic": stat_type
                }
            )

        game_id = kwargs.get("game_id", 0)
        market_details = kwargs.get("market_details", [])

        caller = [
            market_caller(stat_type=market, game_id=game_id)
            for market in market_details
        ]

        results = await asyncio.gather(*caller)

        games = kwargs.get("games", {})
        found_game = games.get(game_id)

        teams = found_game.get("teams", [])
        if not found_game:
            return None

        game_data = GameData(
            start_date=found_game.get("date"),
            game_key_items=[
                team.get("team")
                for team in found_game.get("teams")
            ],
            team_data=TeamData(
                team_a=teams[0].get("team"),
                team_a_abbreviation=teams[0].get("abbr"),
                team_b=teams[1].get("team") if len(teams) == 2 else None,
                team_b_abbreviation=teams[1].get("abbr") if len(teams) == 2 else None
            ),
            league=found_game.get("league"),
            odds=[]
        )

        for result in results:
            for market in result:
                for player in market.get("players"):
                    player_team = player.get("team", '').lower()
                    found_matching_team = next((
                        team.get("team")
                        for team in teams
                        if team.get("team", '').lower() == player_team or
                           team.get("abbr", '').lower() == player_team
                    ), None)

                    if found_matching_team:
                        player_team = found_matching_team

                    player_name = player.get("name")

                    for market in player.get("markets", []):
                        if not market.get("isActive", False):
                            continue

                        condition = market.get("condition")
                        if not condition:
                            continue

                        american_odds = decimal_to_american(market.get("odds"))

                        if american_odds is None:  # suspended / invalid price
                            continue

                        game_data.odds.append(
                            SportsbookStats(
                                league=found_game.get("league"),
                                market=market.get("statistic", {}).get("title"),
                                odds_format=OddsFormat(american_odds=math.floor(american_odds)),
                                bet_team=player_team,
                                bet_type="over" if condition == 3 else "under",
                                line=market.get("value"),
                                bet_player=player_name,
                                future=False
                            )
                        )

        return game_data










    async def _get_gfm(self, session: CurlAsyncSession, **kwargs):
        game_id = kwargs.get("game_id")

        odds = await self.api_caller(
            session=session,
            url=f"{self.book_data.url.get('base_market_url')}/sgmMarkets/gfm/grouped",
            method=self.book_data.method,
            headers={
                **self.book_data.headers,
                **await self.security_token(session=session),
            },
            params={
                "sb": "betus",
                "gameId": game_id,
            }
        )

        games = kwargs.get("games", {})
        found_game = games.get(game_id)

        teams = found_game.get("teams", [])
        if not found_game:
            return None

        game_data = GameData(
            start_date=found_game.get("date"),
            game_key_items=[
                team.get("team")
                for team in found_game.get("teams")
            ],
            team_data=TeamData(
                team_a=teams[0].get("team"),
                team_a_abbreviation=teams[0].get("abbr"),
                team_b=teams[1].get("team") if len(teams) == 2 else None,
                team_b_abbreviation=teams[1].get("abbr") if len(teams) == 2 else None
            ),
            league=found_game.get("league"),
            odds=[]
        )

        team_lookup = {"1": teams[0].get("team"), "2": teams[1].get("team") if len(teams) == 2 else None}

        for odd in odds:
            for market in odd.get("markets", []):
                if not market.get("isActive", False):
                    continue

                condition = next(iter(market.get("condition", [])), None)

                if condition is None:
                    continue

                line = condition.get("value")
                if condition.get("type") == "2" and line is not None:
                    line = -line

                american_odds = decimal_to_american(market.get("odds"))
                if american_odds is None:  # suspended / invalid price
                    continue

                bet_team = team_lookup.get(condition.get("type"))

                game_data.odds.append(
                    SportsbookStats(
                        league=found_game.get("league"),
                        market=odd.get("statistic"),
                        odds_format=OddsFormat(american_odds=math.floor(american_odds)),
                        bet_team=bet_team,
                        bet_type=condition.get("type") if not bet_team else None,
                        line=line,
                        bet_player=None,
                        future=False
                    )
                )

        return game_data

    async def security_token(self, session: CurlAsyncSession):
        """
        Extracts a security token. This is required for all API calls. You must use a new one, each call
        or you will get a replay error.
        """
        token_data = await self.api_caller(
            session=session,
            url=self.book_data.url.get("security_url"),
            json={"sb": "betus"},
            method="POST",
            valid_codes=[201]
        )

        token = token_data.get("token")
        nonce = str(uuid.uuid4())  # Random UUID
        request_time = str(int(time.time() * 1000))  # Unix timestamp in milliseconds

        return {
            "X-Req-Challenge": token,
            "X-Req-Nonce": nonce,
            "X-Req-Time": request_time,
            "X-Req-Version": "v1"
        }

    async def _get_markets(self, session: CurlAsyncSession, game_details: dict, game_id: int):
        league = game_details.get("league", '')

        markets = await self.api_caller(
            session=session,
            url=self.book_data.url.get("market_url"),
            method=self.book_data.method,
            headers={
                **self.book_data.headers,
                **await self.security_token(session=session),
            },
            params={
                "sb": "betus",
                "gfm": 1,
                "league": league,
                "gameId": game_id
            }
        )

        accepted_markets = self.ACCEPTED_LEAGUES.get(league, [])

        return {
            game_id: {
                market_type: details
                for market_type, details in markets.items()
                if market_type.lower() in accepted_markets
            }
        }

    async def _get_leagues(self, session: CurlAsyncSession) -> dict:
        raw_leagues = await self.api_caller(
            session=session,
            url=self.book_data.url.get("league_url"),
            method=self.book_data.method,
            headers={
                **self.book_data.headers,
                **await self.security_token(session=session),
            },
        )

        return {
            league["name"]: league["sport"]
            for league in raw_leagues
            if league.get("isActive", False) and league.get("name", '').lower() in self.ACCEPTED_LEAGUES
        }

    async def _extract_odds(self, session, game_id: int, games: dict, market_type: str, market_details:dict):
        odds = await self.endpoint_extractor(
            session=session,
            endpoint_key=market_type,
            game_id=game_id,
            games=games,
            market_details=market_details,
        )

        return odds

    async def _get_games(self, session: CurlAsyncSession, league_data: dict):
        caller = [
            self.api_caller(
                session=session,
                url=self.book_data.url.get("game_url"),
                method=self.book_data.method,
                headers={
                    **self.book_data.headers,
                    **await self.security_token(session=session),
                },
                params={
                    "sb": "betus",
                    "league": league,
                    "sport": sport
                }
            )

            for league, sport in league_data.items()
        ]

        raw_results = await asyncio.gather(*caller)

        return {
            provider.get("id"): {
                "date": game.get("date"),
                "league": game.get("league"),
                "sport": game.get("sport"),
                "teams": [
                    {
                        "team": team.get("title"),
                        "abbr": team.get('abbreviation'),
                        "id": next((
                            provider.get("id")
                            for provider in team.get("providers", [])
                        ), None)
                    }
                    for team in [*game.get("team1"), *game.get("team2")]
                ]
            }

            for result in raw_results
            for game in result
            if game.get("isActive", False) and not game.get("isFinal", True)
            for provider in game.get("providers", [])
        }




    async def run_book(self) -> list | None:
        async with CurlAsyncSession(impersonate=self.impersonate) as session:
            leagues = await self._get_leagues(session)
            games = await self._get_games(session=session, league_data=leagues)


            raw_markets = [
                self._get_markets(session=session, game_details=game_details, game_id=game_id)
                for game_id, game_details in games.items()
            ]

            markets = await asyncio.gather(*raw_markets)

            raw_odds = [
                self._extract_odds(session=session, game_id=game_id, games=games, market_type=market_type, market_details=market_details)
                for result in markets
                for game_id, game_markets in result.items()
                for market_type, market_details in game_markets.items()
            ]

            raw_odds = await asyncio.gather(*raw_odds)

            events = {}

            for odds in raw_odds:
                if odds and odds.odds:
                    self.add_to_events(events, odds, GameData)

            prop_builder_data = list(events.values())

            await self.store_data(
                data_to_store=prop_builder_data,
                key_name=self.book_data.name,
                wrapped_data=True,
            )

            await self.flush_unmapped()
            return prop_builder_data






if __name__ == "__main__":
    pb = PropBuilder()
    asyncio.run(pb.run_book())
