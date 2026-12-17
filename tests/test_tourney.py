import importlib.metadata
from pathlib import Path

import pytest
from errbot.utils import entry_point_plugins, find_roots

from tourney.tourney import INITIAL_SCORE, MAX_INCREASE

pytest_plugins = ["errbot.backends.test"]


class TestPackaging:
    def test_entry_point_registered(self):
        eps = importlib.metadata.entry_points(group="errbot.plugins")
        names = [ep.name for ep in eps]
        assert "tourney" in names

        ep = next(ep for ep in eps if ep.name == "tourney")
        plugin_cls = ep.load()
        assert plugin_cls.__name__ == "Tourney"

    def test_entry_point_discovers_plug_file(self):
        paths = entry_point_plugins("errbot.plugins")
        plug_files = [Path(p) / "tourney.plug" for p in paths if (Path(p) / "tourney.plug").exists()]
        assert plug_files, "Expected tourney.plug to be discoverable via errbot.plugins entry point"

    def test_repo_root_discovers_plug_file(self):
        repo_root = Path(__file__).resolve().parent.parent
        roots = find_roots(str(repo_root))
        expected = str(repo_root / "src" / "tourney")
        assert expected in roots


class TestTourneyCommands:
    def _plugin(self, testbot):
        return testbot.bot.plugin_manager.plugins["Tourney"]

    def test_plugin_loads_and_shows_in_status(self, testbot):
        testbot.push_message("!status plugins")
        assert "Tourney" in testbot.pop_message()

    def test_elo_add_and_validation(self, testbot):
        testbot.push_message("!elo add")
        assert testbot.pop_message() == "Just name a player"

        testbot.push_message("!elo add alice bob")
        assert testbot.pop_message() == "Just name a player"

        testbot.push_message("!elo add alice")
        assert testbot.pop_message() == "Player alice added"
        assert self._plugin(testbot).get_players()["alice"] == INITIAL_SCORE

        testbot.push_message("!elo add alice")
        assert testbot.pop_message() == "this player already exists"

    def test_elo_remove_and_validation(self, testbot):
        testbot.push_message("!elo remove")
        assert testbot.pop_message() == "Just name a player"

        testbot.push_message("!elo remove alice bob")
        assert testbot.pop_message() == "Just name a player"

        testbot.push_message("!elo remove ghost")
        assert testbot.pop_message() == "this player doesn't exist..."

        testbot.push_message("!elo add alice")
        testbot.pop_message()

        testbot.push_message("!elo remove alice")
        assert testbot.pop_message() == "Player alice removed"
        assert "alice" not in self._plugin(testbot).get_players()

    def test_elo_match_and_ranking_math(self, testbot):
        testbot.push_message("!elo add alice")
        testbot.pop_message()
        testbot.push_message("!elo add bob")
        testbot.pop_message()

        # Equal ratings: correction is exactly MAX_INCREASE / 2 = 16
        testbot.push_message("!elo match alice bob alice")
        response = testbot.pop_message()
        assert "Game added alice won against bob." in response
        assert "alice 1500 -> 1516" in response
        assert "bob 1500 -> 1484" in response

        plugin = self._plugin(testbot)
        players = plugin.get_players()
        assert players["alice"] == pytest.approx(1516.0)
        assert players["bob"] == pytest.approx(1484.0)

        # Upset win by lower-ranked bob yields a larger correction (> 16)
        expected_correction = MAX_INCREASE / (1 + 10 ** ((1484.0 - 1516.0) / 400))
        testbot.push_message("!elo match alice bob bob")
        response = testbot.pop_message()
        assert "Game added bob won against alice." in response

        players = plugin.get_players()
        assert players["bob"] == pytest.approx(1484.0 + expected_correction)
        assert players["alice"] == pytest.approx(1516.0 - expected_correction)
        assert players["bob"] > INITIAL_SCORE > players["alice"]
        assert len(plugin.get_games()) == 2

    def test_elo_match_validation(self, testbot):
        for name in ("alice", "bob", "carol"):
            testbot.push_message(f"!elo add {name}")
            testbot.pop_message()

        testbot.push_message("!elo match alice bob")
        assert testbot.pop_message() == "Syntax : !elo match player1 player2 winner"

        testbot.push_message("!elo match alice unknown alice")
        assert testbot.pop_message() == "Unknown player unknown"

        testbot.push_message("!elo match alice alice alice")
        assert testbot.pop_message() == "Really?... Sorry.. Can't play against yourself (dah...)."

        testbot.push_message("!elo match alice bob carol")
        assert testbot.pop_message() == "The winner of the match did not play ?!"

    def test_elo_rankings(self, testbot):
        testbot.push_message("!elo rankings")
        assert testbot.pop_message() == "No players yet."

        for name in ("alice", "bob", "carol"):
            testbot.push_message(f"!elo add {name}")
            testbot.pop_message()

        testbot.push_message("!elo match alice carol alice")
        testbot.pop_message()

        testbot.push_message("!elo rankings")
        lines = testbot.pop_message().splitlines()
        assert len(lines) == 3
        assert lines[0] == "01 -     alice [1516]"
        assert lines[1] == "02 -       bob [1500]"
        assert lines[2] == "03 -     carol [1484]"

    def test_elo_stats(self, testbot):
        testbot.push_message("!elo stats")
        assert testbot.pop_message() == "No stats yet."

        for name in ("alice", "bob", "carol"):
            testbot.push_message(f"!elo add {name}")
            testbot.pop_message()

        testbot.push_message("!elo match alice bob alice")
        testbot.pop_message()
        testbot.push_message("!elo match alice carol alice")
        testbot.pop_message()
        testbot.push_message("!elo match bob carol bob")
        testbot.pop_message()

        testbot.push_message("!elo stats")
        lines = testbot.pop_message().splitlines()
        assert "Player" in lines[0]
        assert "wins" in lines[0]
        assert "losses" in lines[0]
        # Ordered by (losses - wins): alice (2W, 0L), bob (1W, 1L), carol (0W, 2L)
        assert "alice" in lines[1]
        assert "bob" in lines[2]
        assert "carol" in lines[3]

    def test_elim_start_and_cancel(self, testbot):
        for name in ("alice", "bob", "carol", "dave"):
            testbot.push_message(f"!elo add {name}")
            testbot.pop_message()

        testbot.push_message("!elim start alice bob carol")
        assert testbot.pop_message() == "There are less than 4 people, what is the point of this tournament ?"

        testbot.push_message("!elim start alice bob carol unknown")
        assert testbot.pop_message() == "Unknown player unknown"

        testbot.push_message("!elim start alice bob carol dave")
        response = testbot.pop_message()
        lines = response.splitlines()
        assert len(lines) == 2
        assert all(" vs " in line for line in lines)

        plugin = self._plugin(testbot)
        assert len(plugin["round"]) == 2
        assert len(plugin["round"][0]) == 2
        assert len(plugin["round"][1]) == 1

        testbot.push_message("!elim start alice bob carol dave")
        assert testbot.pop_message() == "Sorry a tournament is already going, use !elim cancel to cancel it"

        testbot.push_message("!elim cancel")
        assert testbot.pop_message() == "Tournament cancelled"
        assert plugin["round"] is None

    def test_elim_start_pads_to_power_of_two_with_byes(self, testbot):
        plugin = self._plugin(testbot)

        # 5 players -> padded to 8 (3 byes), 4 matches in round 0, 3 total rounds
        five = [f"p{i}" for i in range(1, 6)]
        for name in five:
            testbot.push_message(f"!elo add {name}")
            testbot.pop_message()

        testbot.push_message(f"!elim start {' '.join(five)}")
        response = testbot.pop_message()
        assert len(response.splitlines()) == 4
        assert len(plugin["round"]) == 3
        participants = [player for pair in plugin["round"][0] for _, player in pair]
        assert participants.count("bye") == 3
        assert set(five).issubset(participants)

        testbot.push_message("!elim cancel")
        testbot.pop_message()

        # 9 players -> padded to 16 (7 byes), 8 matches in round 0, 4 total rounds
        nine = [f"p{i}" for i in range(1, 10)]
        for name in nine[5:]:
            testbot.push_message(f"!elo add {name}")
            testbot.pop_message()

        testbot.push_message(f"!elim start {' '.join(nine)}")
        response = testbot.pop_message()
        assert len(response.splitlines()) == 8
        assert len(plugin["round"]) == 4
        participants = [player for pair in plugin["round"][0] for _, player in pair]
        assert participants.count("bye") == 7
        assert set(nine).issubset(participants)

    def test_elim_pairings_seeding(self, testbot):
        plugin = self._plugin(testbot)
        seeded = [(1700, "p1"), (1600, "p2"), (1500, "p3"), (1400, "p4")]
        pairs = plugin.elim_pairings(list(seeded))
        assert pairs == [((1700, "p1"), (1500, "p3")), ((1600, "p2"), (1400, "p4"))]
