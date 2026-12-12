import asyncio
import json
import zlib
from datetime import datetime, timezone
import re
import websocket
from Books.Bases.sportsbook_base import SportsbooksBookBase
from Settings.Models.base_models import GameData, OddsFormat, TeamData
from Settings.Models.sportsbooks_models import SportsbookStats
import requests
from Utils.helpers import decimal_to_american


class BetBuilder(SportsbooksBookBase):
    LEAGUES = {
        "NFL": ("3", "6", "4"),  # 30
        "College Football": ("3", "6", "5"),  # 41
        "NBA": ("2", "6", "6"),  # 12
        "College Basketball": ("102", "6", "7"),  # 21
        "Women's College BB": ("2", "6", "19"),  # 2
        "NHL": ("4", "213", "10"),  # 17
        # "Euroleague": ("2", "4", "42"),  # 15
        # "Premier League": ("5", "68", "122"),  # 20
        # "La Liga": ("5", "25", "2332"),  # 20
        # "Serie A": ("5", "16", "178"),  # 20
        # "Bundesliga": ("5", "29", "30"),  # 18
        # "Ligue 1": ("5", "7", "130"),  # 18
        # "Champions League": ("5", "398", "39"),  # 18
        # "MLS": ("5", "6", "22"),  # 2
        # "UFC": ("6", "462", "625"),  # 2
        # "UFC 335": ("6", "462", "71472"),  # 13
        # "Boxing": ("6", "4", "10036"),  # 38
    }

    LEAGUE_MARKETS = {
        "NFL": {
            "3": "Moneyline",
            "5": "Total",
            "6": "Spread",
            # "7": "Team Total 1",
            # "8": "Team Total 2",
            # "9": "Odd / Even",
            # # "18": "Race To",
            # "36": "Team To Score First",
            # # "60": "Winning Margin",
            # "65": "Touchdown Scorers",
            # "85": "Total Interceptions",
            # "86": "Total Player Passing TDs",
            # "87": "Total Player Passing YDs",
            # "88": "Total Player Receiving YDs",
            # "89": "Total Player Rushing YDs",
            # "90": "Total Player Receptions",
            # "91": "Total Player Rush + Rec YDs",
            # "92": "Total Kicking PTs",
            # "93": "Total Touchdowns",
            # "94": "Longest Reception",
            # "95": "Safety",
            # "97": "Longest Field Goal",
            # "98": "Longest Touchdown",
            # "158": "Special Teams or Defensive TD",
            # "166": "Total Field Goals",
            # # "167": "T1 Total Field Goals",
            # # "168": "T2 Total Field Goals",
            # # "173": "T1 Total Touchdowns",
            # # "174": "T2 Total Touchdowns",
            # # "195": "Shortest Touchdown",
            # "202": "Last Player to Score a Touchdown",
            # "223": "Total Rush Yards",
            # "224": "Total Rush Attempts",
            # "227": "Total Pass Completions",
            # "230": "Total Pass Attempts",
            # # "233": "Successful Two Pt Conversion",
            # # "371": "Team1 To Score In Both Halves",
            # # "372": "Team2 To Score In Both Halves",
            # "420": "Total Rushing Attempts",
            # "421": "Total Pass Completions",
            # "422": "Total Pass Attempts",
            # # "452": "Team1 To Score In Every Quarter",
            # # "453": "Team2 To Score In Every Quarter",
            # # "491": "Team 1 Last Player To Score Touchdown",
            # # "492": "Team 2 Last Player To Score Touchdown",
            # "633": "Total Pass+Rush Yards",
            # "634": "Longest Rush",
            # "637": "Largest Lead Of The Game",
            # "650": "Player With Most Receiving Yards",
            # "651": "Player With Most Rushing Yards",
            # "709": "Exact Receptions",
            # "710": "Exact Total Interceptions",
            # "711": "Exact Pass Attempts",
            # "1220": "Scoreless Quarter",
            # "1280": "Player With Most Receptions",
            # "1311": "Exact Rush Attempts",
            # "1317": "Exact Pass Completions",
            # "1321": "Total Passing Yards",
            # "1322": "Total Passing Touchdowns",
            # "1324": "Total Rushing Touchdowns",
            # "1998": "Player With Most Passing Yards",
            # "2012": "Total Extra Points Made",
            # "2306": "Player Total Sacks",
            # "2630": "Total Player Touchdowns",
            # "2965": "Player Passing Yards Bands",
            # "2966": "Player Receiving Yards Bands",
            # "2967": "Player Rushing Yards Bands",
            # "2970": "Exact Player Passing Tds",
        },
        "College Football": {
            "3": "Moneyline",
            "5": "Total",
            "6": "Spread",
            # "9": "Odd / Even",
            # "18": "Race To",
            # "36": "Team To Score First",
            # # "60": "Winning Margin",
            # "65": "Touchdown Scorers",
            # # "69": "T1 Touchdown Scorers",
            # # "70": "T2 Touchdown Scorers",
            # "85": "Total Interceptions",
            # "86": "Total Player Passing TDs",
            # "87": "Total Player Passing YDs",
            # "89": "Total Player Rushing YDs",
            # "93": "Total Touchdowns",
            # # "96": "3 Straight Scores",
            # "158": "Special Teams or Defensive TD",
            # "202": "Last Player to Score a Touchdown",
            # "371": "Team1 To Score In Both Halves",
            # "372": "Team2 To Score In Both Halves",
            # "452": "Team1 To Score In Every Quarter",
            # "453": "Team2 To Score In Every Quarter",
            # # "491": "Team 1 Last Player To Score Touchdown",
            # # "492": "Team 2 Last Player To Score Touchdown",
            # "633": "Total Pass+Rush Yards",
            # "634": "Longest Rush",
            # # "1220": "Scoreless Quarter",
            # "2630": "Total Player Touchdowns",
            # "2965": "Player Passing Yards Bands",
            # "2967": "Player Rushing Yards Bands",
        },
        "NBA": {
            "3": "Moneyline",
            "5": "Total",
            "6": "Spread",
            # "7": "Team Total 1",
            # "8": "Team Total 2",
            # "9": "Odd / Even",
            # "14": "Odd/Even Team 1",
            # "15": "Odd/Even Team 2",
            # "17": "HalfTime / FullTime",
            # "18": "Race To",
            # "60": "Winning Margin",
            # "77": "Player Total 3pt FGM",
            # "78": "Total Assists",
            # "79": "Player Total Blocks",
            # "80": "Player Total Points",
            # "82": "Player Total Steals",
            # "83": "Player Total Rebounds",
            # "99": "Player Double Double",
            # "100": "Player Triple Double",
            # "197": "Total Player Points And Assists",
            # "198": "Total Player Points, Rebounds, And Assists",
            # "199": "Total Player Assists And Rebounds",
            # "200": "Total Player Points And Rebounds",
            # "314": "Three Pointers Made (3-way)",
            # "315": "Team Assists (3-way)",
            # "316": "Team Rebounds (3-way)",
            # "317": "Team Fouls (3-way)",
            # "380": "Player Total Turnovers",
            # "448": "Total Point Bands",
            "1221": "Fouls Spread",
            # "1906": "Player To Score First Basket",
            # "2829": "Player Points Bands",
            # "2831": "Player Points And Assists Bands",
            # "2832": "Player Points, Rebounds And Assists Bands",
            # "2833": "Player Points And Rebounds Bands",
            # "2834": "Player Rebounds Bands",
            # "2835": "Player Assists Bands",
            # "2836": "Player Rebounds And Assists Bands",
            # "2837": "Player Exact Assists",
            # "2838": "Player Exact Steals",
            # "2839": "Player Exact Rebounds",
            # "2851": "Player Exact Points",
            # "2854": "Player Exact 3 Point Fg Made",
        },
        "College Basketball": {
            "3": "Moneyline",
            "5": "Total",
            "6": "Spread",
            # "7": "Team Total 1",
            # "8": "Team Total 2",
            # "9": "Odd / Even",
            # "14": "Odd/Even Team 1",
            # "15": "Odd/Even Team 2",
            # "17": "HalfTime / FullTime",
            # "18": "Race To",
            # "60": "Winning Margin",
            # "77": "Player Total 3pt FGM",
            # "78": "Total Assists",
            # "80": "Player Total Points",
            # "83": "Player Total Rebounds",
            # "380": "Player Total Turnovers",
            # "2829": "Player Points Bands",
            # "2834": "Player Rebounds Bands",
            # "2835": "Player Assists Bands",
            # "2837": "Player Exact Assists",
            # "2851": "Player Exact Points",
            # "2854": "Player Exact 3 Point Fg Made",
        },
        "Women's College BB": {
            "3": "Moneyline",
            "5": "Total",
            "6": "Spread",
            # "9": "Odd / Even",
        },
        "NHL": {
            "3": "Moneyline",
            "5": "Puckline",
            "6": "Spread",
            # "7": "Team Total 1",
            # "8": "Team Total 2",
            # "61": "First Player To Score (Own Goals Do Not Count)",
            # "62": "Last Player To Score (Own Goals Do Not Count)",
            # "78": "Total Assists",
            # "80": "Player Total Points",
            # "81": "Player Total Goals",
            # "215": "Total Player Shots On Goal",
            # "216": "Total Player Powerplay Points",
        },
        # "Euroleague": {
        #     "3": "Moneyline",
        #     "5": "Total",
        # },
        # "Premier League": {
        #     "2": "Double Chance",
        #     "4": "Draw No Bet",
        #     "5": "Total",
        #     "6": "Spread",
        #     "7": "Team Total 1",
        #     "8": "Team Total 2",
        #     "9": "Odd / Even",
        #     "14": "Odd/Even Team 1",
        #     "15": "Odd/Even Team 2",
        #     "16": "Exact Score",
        #     "17": "HalfTime / FullTime",
        #     # "18": "Race To",
        #     "22": "Both Teams To Score",
        #     "36": "Team To Score First",
        #     "61": "First Player To Score (Own Goals Do Not Count)",
        #     "62": "Last Player To Score (Own Goals Do Not Count)",
        #     "63": "First Player To Score For Team1",
        #     "64": "First Player To Score For Team2",
        #     "78": "Total Assists",
        #     "81": "Player Total Goals",
        #     "101": "Total Corners",
        #     "102": "ML Corners",
        #     "103": "Spread Corners",
        #     "122": "Last Team To Score",
        #     "144": "Last Player To Score Team 1",
        #     "145": "Last Player To Score Team 2",
        #     "149": "Race To Corners",
        #     "152": "Total Cards",
        #     "153": "Own Goal",
        #     "162": "First Goal Method",
        #     "163": "T1 Win To Nil",
        #     "164": "T2 Win To Nil",
        #     "208": "Total Shots on Target",
        #     "209": "Spread Shots on Target",
        #     "215": "Total Player Shots On Goal",
        #     "307": "Goal Before",
        #     "308": "Goal After",
        #     "330": "First Goal Time",
        #     "341": "10 Minute Result",
        #     "342": "10 Minute Total",
        #     "346": "15 Minute Result",
        #     "347": "30 Minute Result",
        #     "354": "Player To Be Sent Off",
        #     "357": "Player To Be Booked",
        #     "358": "Team 1 Total Corners",
        #     "359": "Team 2 Total Corners",
        #     "364": "Last Corner",
        #     "366": "Total Red Cards",
        #     "371": "Team1 To Score In Both Halves",
        #     "372": "Team2 To Score In Both Halves",
        #     "382": "Team 2 Win From Behind",
        #     "383": "Team 1 Win From Behind",
        #     "391": "Total Goal Kicks",
        #     "395": "Team 1 Shots On Target",
        #     "396": "Team 2 Shots On Target",
        #     "422": "Total Pass Attempts",
        #     "456": "Team1 To Win In Both Halves",
        #     "457": "Team2 To Win In Both Halves",
        #     "578": "Team 1 Win In Either Half",
        #     "579": "Team 2 Win In Either Half",
        #     "593": "Double Chance Corners",
        #     "975": "Cards Spread",
        #     "976": "Offsides Spread",
        #     "986": "Total Throw-ins",
        #     "987": "Team 1 Total Throw-ins",
        #     "988": "Team 2 Total Throw-ins",
        #     "1740": "Total Player Shots",
        #     "1865": "Total Solo Tackles",
        #     "1922": "Total Fouls",
        #     "2215": "Total Offsides",
        #     "2234": "Odd Even Corners",
        #     "2373": "Total Tackles",
        #     "2377": "Team1 Total Tackles",
        #     "2378": "Team2 Total Tackles",
        #     "2567": "Team Total 1 Cards",
        #     "2568": "Team Total 2 Cards",
        #     "2692": "T1 Total Offsides",
        #     "2693": "T2 Total Offsides",
        #     "2766": "Will A Penalty Be Awarded",
        #     "2810": "Player Total Fouls Committed",
        #     "2824": "Player Total Fouls Won",
        #     "2825": "Player Total Goals + Assists",
        #     "2826": "Player Total Offsides",
        #     "2860": "Player Total Cards",
        #     "2948": "Most Cards",
        # },
        # "La Liga": {
        #     "2": "Double Chance",
        #     "4": "Draw No Bet",
        #     "5": "Total",
        #     "6": "Spread",
        #     "7": "Team Total 1",
        #     "8": "Team Total 2",
        #     "9": "Odd / Even",
        #     "14": "Odd/Even Team 1",
        #     "15": "Odd/Even Team 2",
        #     "16": "Exact Score",
        #     "17": "HalfTime / FullTime",
        #     "18": "Race To",
        #     "22": "Both Teams To Score",
        #     "36": "Team To Score First",
        #     "61": "First Player To Score (Own Goals Do Not Count)",
        #     "62": "Last Player To Score (Own Goals Do Not Count)",
        #     "63": "First Player To Score For Team1",
        #     "64": "First Player To Score For Team2",
        #     "78": "Total Assists",
        #     "81": "Player Total Goals",
        #     "101": "Total Corners",
        #     "102": "ML Corners",
        #     "103": "Spread Corners",
        #     "122": "Last Team To Score",
        #     "144": "Last Player To Score Team 1",
        #     "145": "Last Player To Score Team 2",
        #     "149": "Race To Corners",
        #     "152": "Total Cards",
        #     "153": "Own Goal",
        #     "162": "First Goal Method",
        #     "163": "T1 Win To Nil",
        #     "164": "T2 Win To Nil",
        #     "208": "Total Shots on Target",
        #     "215": "Total Player Shots On Goal",
        #     "307": "Goal Before",
        #     "308": "Goal After",
        #     "330": "First Goal Time",
        #     "341": "10 Minute Result",
        #     "342": "10 Minute Total",
        #     "346": "15 Minute Result",
        #     "347": "30 Minute Result",
        #     "354": "Player To Be Sent Off",
        #     "357": "Player To Be Booked",
        #     "358": "Team 1 Total Corners",
        #     "359": "Team 2 Total Corners",
        #     "364": "Last Corner",
        #     "366": "Total Red Cards",
        #     "371": "Team1 To Score In Both Halves",
        #     "372": "Team2 To Score In Both Halves",
        #     "382": "Team 2 Win From Behind",
        #     "383": "Team 1 Win From Behind",
        #     "395": "Team 1 Shots On Target",
        #     "396": "Team 2 Shots On Target",
        #     "422": "Total Pass Attempts",
        #     "456": "Team1 To Win In Both Halves",
        #     "457": "Team2 To Win In Both Halves",
        #     "578": "Team 1 Win In Either Half",
        #     "579": "Team 2 Win In Either Half",
        #     "593": "Double Chance Corners",
        #     "975": "Cards Spread",
        #     "1740": "Total Player Shots",
        #     "1865": "Total Solo Tackles",
        #     "1922": "Total Fouls",
        #     "2215": "Total Offsides",
        #     "2234": "Odd Even Corners",
        #     "2567": "Team Total 1 Cards",
        #     "2568": "Team Total 2 Cards",
        #     "2692": "T1 Total Offsides",
        #     "2693": "T2 Total Offsides",
        #     "2766": "Will A Penalty Be Awarded",
        #     "2810": "Player Total Fouls Committed",
        #     "2824": "Player Total Fouls Won",
        #     "2825": "Player Total Goals + Assists",
        #     "2826": "Player Total Offsides",
        #     "2860": "Player Total Cards",
        #     "2948": "Most Cards",
        # },
        # "Serie A": {
        #     "2": "Double Chance",
        #     "4": "Draw No Bet",
        #     "5": "Total",
        #     "6": "Spread",
        #     "7": "Team Total 1",
        #     "8": "Team Total 2",
        #     "9": "Odd / Even",
        #     "14": "Odd/Even Team 1",
        #     "15": "Odd/Even Team 2",
        #     "16": "Exact Score",
        #     "17": "HalfTime / FullTime",
        #     "18": "Race To",
        #     "22": "Both Teams To Score",
        #     "36": "Team To Score First",
        #     "61": "First Player To Score (Own Goals Do Not Count)",
        #     "62": "Last Player To Score (Own Goals Do Not Count)",
        #     "63": "First Player To Score For Team1",
        #     "64": "First Player To Score For Team2",
        #     "78": "Total Assists",
        #     "81": "Player Total Goals",
        #     "101": "Total Corners",
        #     "102": "ML Corners",
        #     "103": "Spread Corners",
        #     "122": "Last Team To Score",
        #     "144": "Last Player To Score Team 1",
        #     "145": "Last Player To Score Team 2",
        #     "149": "Race To Corners",
        #     "152": "Total Cards",
        #     "153": "Own Goal",
        #     "162": "First Goal Method",
        #     "163": "T1 Win To Nil",
        #     "164": "T2 Win To Nil",
        #     "208": "Total Shots on Target",
        #     "215": "Total Player Shots On Goal",
        #     "307": "Goal Before",
        #     "308": "Goal After",
        #     "330": "First Goal Time",
        #     "341": "10 Minute Result",
        #     "342": "10 Minute Total",
        #     "346": "15 Minute Result",
        #     "347": "30 Minute Result",
        #     "354": "Player To Be Sent Off",
        #     "357": "Player To Be Booked",
        #     "358": "Team 1 Total Corners",
        #     "359": "Team 2 Total Corners",
        #     "364": "Last Corner",
        #     "366": "Total Red Cards",
        #     "371": "Team1 To Score In Both Halves",
        #     "372": "Team2 To Score In Both Halves",
        #     "382": "Team 2 Win From Behind",
        #     "383": "Team 1 Win From Behind",
        #     "395": "Team 1 Shots On Target",
        #     "396": "Team 2 Shots On Target",
        #     "422": "Total Pass Attempts",
        #     "456": "Team1 To Win In Both Halves",
        #     "457": "Team2 To Win In Both Halves",
        #     "578": "Team 1 Win In Either Half",
        #     "579": "Team 2 Win In Either Half",
        #     "593": "Double Chance Corners",
        #     "975": "Cards Spread",
        #     "1740": "Total Player Shots",
        #     "1865": "Total Solo Tackles",
        #     "1922": "Total Fouls",
        #     "2215": "Total Offsides",
        #     "2234": "Odd Even Corners",
        #     "2567": "Team Total 1 Cards",
        #     "2568": "Team Total 2 Cards",
        #     "2692": "T1 Total Offsides",
        #     "2693": "T2 Total Offsides",
        #     "2766": "Will A Penalty Be Awarded",
        #     "2810": "Player Total Fouls Committed",
        #     "2824": "Player Total Fouls Won",
        #     "2825": "Player Total Goals + Assists",
        #     "2826": "Player Total Offsides",
        #     "2860": "Player Total Cards",
        #     "2948": "Most Cards",
        # },
        # "Bundesliga": {
        #     "2": "Double Chance",
        #     "4": "Draw No Bet",
        #     "5": "Total",
        #     "6": "Spread",
        #     "7": "Team Total 1",
        #     "8": "Team Total 2",
        #     "9": "Odd / Even",
        #     "14": "Odd/Even Team 1",
        #     "15": "Odd/Even Team 2",
        #     "16": "Exact Score",
        #     "17": "HalfTime / FullTime",
        #     "18": "Race To",
        #     "22": "Both Teams To Score",
        #     "36": "Team To Score First",
        #     "61": "First Player To Score (Own Goals Do Not Count)",
        #     "62": "Last Player To Score (Own Goals Do Not Count)",
        #     "63": "First Player To Score For Team1",
        #     "64": "First Player To Score For Team2",
        #     "78": "Total Assists",
        #     "81": "Player Total Goals",
        #     "101": "Total Corners",
        #     "102": "ML Corners",
        #     "103": "Spread Corners",
        #     "122": "Last Team To Score",
        #     "144": "Last Player To Score Team 1",
        #     "145": "Last Player To Score Team 2",
        #     "149": "Race To Corners",
        #     "152": "Total Cards",
        #     "153": "Own Goal",
        #     "162": "First Goal Method",
        #     "163": "T1 Win To Nil",
        #     "164": "T2 Win To Nil",
        #     "208": "Total Shots on Target",
        #     "215": "Total Player Shots On Goal",
        #     "307": "Goal Before",
        #     "308": "Goal After",
        #     "330": "First Goal Time",
        #     "341": "10 Minute Result",
        #     "342": "10 Minute Total",
        #     "346": "15 Minute Result",
        #     "347": "30 Minute Result",
        #     "354": "Player To Be Sent Off",
        #     "357": "Player To Be Booked",
        #     "358": "Team 1 Total Corners",
        #     "359": "Team 2 Total Corners",
        #     "364": "Last Corner",
        #     "366": "Total Red Cards",
        #     "371": "Team1 To Score In Both Halves",
        #     "372": "Team2 To Score In Both Halves",
        #     "382": "Team 2 Win From Behind",
        #     "383": "Team 1 Win From Behind",
        #     "395": "Team 1 Shots On Target",
        #     "396": "Team 2 Shots On Target",
        #     "422": "Total Pass Attempts",
        #     "456": "Team1 To Win In Both Halves",
        #     "457": "Team2 To Win In Both Halves",
        #     "578": "Team 1 Win In Either Half",
        #     "579": "Team 2 Win In Either Half",
        #     "593": "Double Chance Corners",
        #     "975": "Cards Spread",
        #     "1740": "Total Player Shots",
        #     "1865": "Total Solo Tackles",
        #     "1922": "Total Fouls",
        #     "2215": "Total Offsides",
        #     "2234": "Odd Even Corners",
        #     "2373": "Total Tackles",
        #     "2377": "Team1 Total Tackles",
        #     "2378": "Team2 Total Tackles",
        #     "2567": "Team Total 1 Cards",
        #     "2568": "Team Total 2 Cards",
        #     "2692": "T1 Total Offsides",
        #     "2693": "T2 Total Offsides",
        #     "2766": "Will A Penalty Be Awarded",
        #     "2810": "Player Total Fouls Committed",
        #     "2824": "Player Total Fouls Won",
        #     "2825": "Player Total Goals + Assists",
        #     "2826": "Player Total Offsides",
        #     "2860": "Player Total Cards",
        #     "2948": "Most Cards",
        # },
        # "Ligue 1": {
        #     "2": "Double Chance",
        #     "4": "Draw No Bet",
        #     "5": "Total",
        #     "6": "Spread",
        #     "7": "Team Total 1",
        #     "8": "Team Total 2",
        #     "9": "Odd / Even",
        #     "14": "Odd/Even Team 1",
        #     "15": "Odd/Even Team 2",
        #     "16": "Exact Score",
        #     "17": "HalfTime / FullTime",
        #     "18": "Race To",
        #     "22": "Both Teams To Score",
        #     "36": "Team To Score First",
        #     "61": "First Player To Score (Own Goals Do Not Count)",
        #     "62": "Last Player To Score (Own Goals Do Not Count)",
        #     "63": "First Player To Score For Team1",
        #     "64": "First Player To Score For Team2",
        #     "78": "Total Assists",
        #     "81": "Player Total Goals",
        #     "101": "Total Corners",
        #     "102": "ML Corners",
        #     "103": "Spread Corners",
        #     "122": "Last Team To Score",
        #     "144": "Last Player To Score Team 1",
        #     "145": "Last Player To Score Team 2",
        #     "149": "Race To Corners",
        #     "152": "Total Cards",
        #     "153": "Own Goal",
        #     "162": "First Goal Method",
        #     "163": "T1 Win To Nil",
        #     "164": "T2 Win To Nil",
        #     "208": "Total Shots on Target",
        #     "215": "Total Player Shots On Goal",
        #     "307": "Goal Before",
        #     "308": "Goal After",
        #     "330": "First Goal Time",
        #     "341": "10 Minute Result",
        #     "342": "10 Minute Total",
        #     "346": "15 Minute Result",
        #     "347": "30 Minute Result",
        #     "354": "Player To Be Sent Off",
        #     "357": "Player To Be Booked",
        #     "358": "Team 1 Total Corners",
        #     "359": "Team 2 Total Corners",
        #     "364": "Last Corner",
        #     "366": "Total Red Cards",
        #     "371": "Team1 To Score In Both Halves",
        #     "372": "Team2 To Score In Both Halves",
        #     "382": "Team 2 Win From Behind",
        #     "383": "Team 1 Win From Behind",
        #     "395": "Team 1 Shots On Target",
        #     "396": "Team 2 Shots On Target",
        #     "422": "Total Pass Attempts",
        #     "456": "Team1 To Win In Both Halves",
        #     "457": "Team2 To Win In Both Halves",
        #     "578": "Team 1 Win In Either Half",
        #     "579": "Team 2 Win In Either Half",
        #     "593": "Double Chance Corners",
        #     "975": "Cards Spread",
        #     "1740": "Total Player Shots",
        #     "1865": "Total Solo Tackles",
        #     "1922": "Total Fouls",
        #     "2215": "Total Offsides",
        #     "2234": "Odd Even Corners",
        #     "2373": "Total Tackles",
        #     "2377": "Team1 Total Tackles",
        #     "2378": "Team2 Total Tackles",
        #     "2567": "Team Total 1 Cards",
        #     "2568": "Team Total 2 Cards",
        #     "2692": "T1 Total Offsides",
        #     "2693": "T2 Total Offsides",
        #     "2766": "Will A Penalty Be Awarded",
        #     "2810": "Player Total Fouls Committed",
        #     "2824": "Player Total Fouls Won",
        #     "2825": "Player Total Goals + Assists",
        #     "2826": "Player Total Offsides",
        #     "2860": "Player Total Cards",
        #     "2948": "Most Cards",
        # },
        # "Champions League": {
        #     "2": "Double Chance",
        #     "4": "Draw No Bet",
        #     "5": "Total",
        #     "6": "Spread",
        #     "7": "Team Total 1",
        #     "8": "Team Total 2",
        #     "9": "Odd / Even",
        #     "14": "Odd/Even Team 1",
        #     "15": "Odd/Even Team 2",
        #     "16": "Exact Score",
        #     "18": "Race To",
        #     "22": "Both Teams To Score",
        #     "36": "Team To Score First",
        #     "61": "First Player To Score (Own Goals Do Not Count)",
        #     "62": "Last Player To Score (Own Goals Do Not Count)",
        #     "63": "First Player To Score For Team1",
        #     "64": "First Player To Score For Team2",
        #     "122": "Last Team To Score",
        #     "144": "Last Player To Score Team 1",
        #     "145": "Last Player To Score Team 2",
        #     "153": "Own Goal",
        #     "162": "First Goal Method",
        #     "307": "Goal Before",
        #     "308": "Goal After",
        #     "330": "First Goal Time",
        #     "341": "10 Minute Result",
        #     "342": "10 Minute Total",
        #     "346": "15 Minute Result",
        #     "347": "30 Minute Result",
        #     "371": "Team1 To Score In Both Halves",
        #     "372": "Team2 To Score In Both Halves",
        #     "382": "Team 2 Win From Behind",
        #     "383": "Team 1 Win From Behind",
        #     "578": "Team 1 Win In Either Half",
        #     "579": "Team 2 Win In Either Half",
        # },
        # "MLS": {
        #     "2": "Double Chance",
        #     "4": "Draw No Bet",
        #     "5": "Total",
        #     "6": "Spread",
        #     "7": "Team Total 1",
        #     "8": "Team Total 2",
        #     "9": "Odd / Even",
        #     "14": "Odd/Even Team 1",
        #     "15": "Odd/Even Team 2",
        #     "16": "Exact Score",
        #     "17": "HalfTime / FullTime",
        #     "18": "Race To",
        #     "22": "Both Teams To Score",
        #     "33": "To Qualify",
        #     "36": "Team To Score First",
        #     "61": "First Player To Score (Own Goals Do Not Count)",
        #     "62": "Last Player To Score (Own Goals Do Not Count)",
        #     "63": "First Player To Score For Team1",
        #     "64": "First Player To Score For Team2",
        #     "78": "Total Assists",
        #     "81": "Player Total Goals",
        #     "101": "Total Corners",
        #     "102": "ML Corners",
        #     "103": "Spread Corners",
        #     "122": "Last Team To Score",
        #     "144": "Last Player To Score Team 1",
        #     "145": "Last Player To Score Team 2",
        #     "149": "Race To Corners",
        #     "152": "Total Cards",
        #     "153": "Own Goal",
        #     "162": "First Goal Method",
        #     "208": "Total Shots on Target",
        #     "215": "Total Player Shots On Goal",
        #     "307": "Goal Before",
        #     "308": "Goal After",
        #     "330": "First Goal Time",
        #     "341": "10 Minute Result",
        #     "342": "10 Minute Total",
        #     "346": "15 Minute Result",
        #     "347": "30 Minute Result",
        #     "354": "Player To Be Sent Off",
        #     "357": "Player To Be Booked",
        #     "358": "Team 1 Total Corners",
        #     "359": "Team 2 Total Corners",
        #     "364": "Last Corner",
        #     "366": "Total Red Cards",
        #     "371": "Team1 To Score In Both Halves",
        #     "372": "Team2 To Score In Both Halves",
        #     "382": "Team 2 Win From Behind",
        #     "383": "Team 1 Win From Behind",
        #     "395": "Team 1 Shots On Target",
        #     "396": "Team 2 Shots On Target",
        #     "456": "Team1 To Win In Both Halves",
        #     "457": "Team2 To Win In Both Halves",
        #     "578": "Team 1 Win In Either Half",
        #     "579": "Team 2 Win In Either Half",
        #     "593": "Double Chance Corners",
        #     "975": "Cards Spread",
        #     "1740": "Total Player Shots",
        #     "1865": "Total Solo Tackles",
        #     "2234": "Odd Even Corners",
        #     "2567": "Team Total 1 Cards",
        #     "2568": "Team Total 2 Cards",
        #     "2766": "Will A Penalty Be Awarded",
        #     "2810": "Player Total Fouls Committed",
        #     "2824": "Player Total Fouls Won",
        #     "2825": "Player Total Goals + Assists",
        #     "2826": "Player Total Offsides",
        #     "2860": "Player Total Cards",
        #     "2948": "Most Cards",
        # },
        # "UFC 335": {
        #     "3": "Moneyline",
        #     "5": "Total",
        # },
        # "Boxing": {
        #     "3": "Moneyline",
        #     "5": "Total",
        #     "449": "Fight To Go The Distance",
        #     "462": "Individual Round Betting",
        #     "476": "Fight Outcome 3-way",
        #     "512": "Final Judgement",
        #     "513": "To Win In 60 Seconds",
        #     "514": "Down But Wins",
        #     "585": "When Will The Fight Be Won? Round Group Betting 1 (12 Rounds)",
        #     "586": "When Will The Fight Be Won? Round Group Betting 2 (12 Rounds)",
        #     "587": "When Will The Fight Be Won? Round Group Betting 3 (12 Rounds)",
        #     "588": "When Will The Fight Be Won? Round Group Betting 4 (12 Rounds)",
        #     "589": "When Will The Fight Be Won? Round Group Betting 1 (10 Rounds)",
        #     "590": "When Will The Fight Be Won? Round Group Betting 2 (10 Rounds)",
        #     "1721": "Over How Many Rounds Will The Bout Go",
        # },
    }

    LEAGUE_PERIODS = {
        "NFL": {"h1": "1st Half", "h2": "2nd Half", "m": "Game", "s1": "1st Quarter", "s5": "Overtime"},
        "College Football": {"h1": "1st Half", "m": "Game", "s1": "1st Quarter", "s5": "Overtime"},
        "NBA": {"h1": "1st Half", "h2": "2nd Half", "m": "Game", "s1": "1st Quarter", "s2": "2nd Quarter",
                "s3": "3rd Quarter", "s4": "4th Quarter", "s5": "Overtime"},
        "College Basketball": {"h1": "1st Half", "h2": "2nd Half", "m": "Game", "s5": "Overtime"},
        "Women's College BB": {"h1": "1st Half", "m": "Game", "s1": "1st Quarter"},
        "NHL": {"h1": "1st Half", "m": "Match (Including OT)", "s1": "1st Period", "s2": "2nd Period",
                "s3": "3rd Period"},
        "Euroleague": {"h2": "2nd Half", "m": "Game", "s5": "Overtime"},
        "Premier League": {"h1": "1st Half", "h2": "2nd Half", "m": "Match"},
        "La Liga": {"h1": "1st Half", "h2": "2nd Half", "m": "Match"},
        "Serie A": {"h1": "1st Half", "h2": "2nd Half", "m": "Match"},
        "Bundesliga": {"h1": "1st Half", "h2": "2nd Half", "m": "Match"},
        "Ligue 1": {"h1": "1st Half", "h2": "2nd Half", "m": "Match"},
        "Champions League": {"h1": "1st Half", "h2": "2nd Half", "m": "Match"},
        "MLS": {"h1": "1st Half", "h2": "2nd Half", "m": "Match"},
        "UFC 335": {"m": "Match", "s1": "1st Round"},
        "Boxing": {"m": "Match"},
    }

    LINE_SET = "U0VWU1NWUkJSMFU9"

    def __init__(self):
        super().__init__(book_name="bet_builder")

    def _bettable_markets(self, event_id: str) -> set:
        response = requests.post(
            f"{self.book_data.url.get('main_url')}/betLobbyV2/logic/",
            json={"a": "getEventsAndCorrelations", "eventIds": [event_id]}
        ).json()

        allowed = set()
        for rule in (response or {}).get(event_id, []):
            for i in range(len(rule) - 1):
                if isinstance(rule[i], str) and re.fullmatch(r"m|h\d|s\d+", rule[i]) and isinstance(rule[i + 1], int):
                    allowed.add(f"{rule[i]}:{rule[i + 1]}")

        return allowed

    def send(self, ws, room):
        """Ask the server to start sending us one 'room' (a data feed)."""
        ws.send("42" + json.dumps(["subscribe", [room]]))

    def unzip(self, data):
        """The server sends data gzipped. This turns it back into a Python dict."""
        return json.loads(zlib.decompress(data, 47))

    def _extract_odds(self):
        ws = websocket.create_connection("wss://pandora.ganchrow.com/socket.io/?EIO=4&transport=websocket",
                                         header=[f"Origin: {self.book_data.url.get('main_url')}"])
        ws.settimeout(10)

        room = None
        games = {}
        odds = {}

        try:
            while True:
                try:
                    msg = ws.recv()
                except websocket.WebSocketTimeoutException:
                    break  # Nothing else.

                if isinstance(msg, str):
                    if msg == "2":  # Send Pong
                        ws.send("3")
                    elif msg.startswith("0"):
                        ws.send("40")
                    elif msg.startswith("40"):  # Ask for game list
                        self.send(ws, f"prematch.main.{self.LINE_SET}.eventData")
                    elif msg.startswith("451-"):  # Next binary message belongs to this room
                        room = json.loads(msg[msg.index("["):])[0]
                    continue

                data = self.unzip(msg)
                if data.get("isDiff"):  # Small updates -> we ignore.
                    continue

                if room.endswith(".eventData"):  # Game List -> Loop through
                    sports = data["payload"]["s"]
                    for name, (sport, country, league) in self.LEAGUES.items():
                        league_games = sports.get(sport, {}).get(country, {}).get(league, {})
                        for event_id, info in league_games.items():
                            status = info[-1] if isinstance(info[-1], dict) else {}
                            if status.get("s") != 0:  # Not open on the site yet.
                                continue

                            games[event_id] = {
                                "league": name,
                                "game": f"{info[0][0]} vs {info[1][0]}",
                                "start": datetime.fromtimestamp(info[2], tz=timezone.utc),
                            }
                            self.send(ws, f"prematch.main.{self.LINE_SET}.eventCoefficients.{event_id}")
                    if not games:
                        break

                elif ".eventCoefficients." in room:  # Odds for one game.
                    odds[data["payload"]["id"]] = data["payload"]["c"]
                    if len(odds) >= len(games):
                        break
        finally:
            ws.close()

        # Valid bettable markets.
        allowed = {}
        for name in self.LEAGUES:
            first_id = next((eid for eid, game in games.items() if game["league"] == name), None)
            if first_id:
                allowed[name] = self._bettable_markets(first_id)

        # Keep only bettable markets.
        filtered = {}
        for event_id, periods in odds.items():
            if not isinstance(periods, dict):
                continue

            is_good = allowed.get(games[event_id]["league"]) or None
            filtered[event_id] = {
                period: {mid: market for mid, market in markets.items() if
                         is_good is None or f"{period}:{mid}" in is_good}
                for period, markets in periods.items()
                if isinstance(markets, dict)
            }

        return {"games": games, "odds": filtered}
    
    def _get_line(self, key, is_player):
        number = float(key)

        if not is_player:
            return number

        line = (int(number) // 65536) / 100

        if line < 0.5:
            return None

        return line if (line * 2).is_integer() else round(line * 10, 1)

    def _merge_data(self, games: dict, odds: dict) -> list:
        data = []

        for event_id, periods in odds.items():
            game = games[event_id]
            team_a, team_b = game["game"].split(" vs ", maxsplit=1)
            league_markets = self.LEAGUE_MARKETS.get(game["league"], {})
            league_periods = self.LEAGUE_PERIODS.get(game["league"], {})

            for period, markets in periods.items():
                period_name = league_periods.get(period, period)

                for market_id, market in markets.items():
                    if market_id not in league_markets:
                        continue

                    players = market.get("d", {})

                    market_name = league_markets[market_id]
                    if period != "m":
                        market_name = f"{period_name} {market_name}"

                    for key, price in market.get("o", {}).items():
                        prices = price if isinstance(price, list) else [price]
                        prices = [p for p in prices if isinstance(p, (int, float))]
                        if not prices:
                            continue

                        line = self._get_line(key, bool(players)) if isinstance(price, list) else None
                        name_lower = market_name.lower()
                        is_spread = "spread" in name_lower and "exact" not in name_lower

                        if len(prices) == 1:  # moneyline
                            selections = [({"1": team_a, "2": team_b}.get(key, key), line)]
                        elif is_spread:  # spread: team_b gets the opposite line
                            selections = [(team_a, line), (team_b, -line if line is not None else None)]
                        else:  # totals + player props
                            selections = [("Over", line), ("Under", line)]

                        for (selection, selection_line), decimal_odds in zip(selections, prices):
                            american_odds = decimal_to_american(decimal_odds)
                            if american_odds is None:  # suspended / invalid price
                                continue

                            is_team = selection in (team_a, team_b)
                            data.append(
                                GameData(
                                    start_date=game["start"].isoformat(),
                                    game_key_items=[team_a, team_b],
                                    league=game["league"],
                                    team_data=TeamData(team_a=team_a, team_b=team_b),
                                    odds=[
                                        SportsbookStats(
                                            league=game["league"],
                                            market=market_name,
                                            odds_format=OddsFormat(american_odds=round(american_odds)),
                                            bet_team=selection if is_team else None,
                                            bet_type=None if is_team else selection,
                                            line=selection_line,
                                            bet_player=players.get(key),
                                            future=False,
                                        )
                                    ],
                                )
                            )

        return data

    async def run_book(self) -> list | None:
        odds_data = self._extract_odds()
        merged = self._merge_data(odds_data["games"], odds_data["odds"])

        events = {}
        for item in merged:
            self.add_to_events(events, item, GameData)

        bet_builder_data = list(events.values())

        await self.store_data(
            data_to_store=bet_builder_data,
            key_name=self.book_data.name,
            wrapped_data=True,
        )

        await self.flush_unmapped()
        return bet_builder_data


if __name__ == "__main__":
    bb = BetBuilder()
    asyncio.run(bb.run_book())
