from datetime import datetime
from math import ceil, log2

from errbot import BotPlugin, botcmd

MAX_INCREASE = 32
INITIAL_SCORE = 1500


class Tourney(BotPlugin):
    def get_games(self):
        return self.get("games_record", [])

    def add_game(self, winner, loser):
        games = self.get_games()
        games.append((winner, loser, datetime.now()))
        self["games_record"] = games

    def get_players(self):
        return self.get("players", {})

    def add_players(self, name):
        players = self.get_players()
        players[name] = INITIAL_SCORE
        self["players"] = players

    def remove_players(self, name):
        players = self.get_players()
        del players[name]
        self["players"] = players

    def add_game_result(self, winner, loser):
        players = self.get_players()
        self.add_game(winner, loser)
        winner_oldrank = players[winner]
        loser_oldrank = players[loser]

        elo_correction = MAX_INCREASE / (1 + 10 ** ((winner_oldrank - loser_oldrank) / 400))
        winner_rank = winner_oldrank + elo_correction
        loser_rank = loser_oldrank - elo_correction
        players[winner] = winner_rank
        players[loser] = loser_rank
        self["players"] = players
        return (winner_oldrank, winner_rank), (loser_oldrank, loser_rank)

    @botcmd(split_args_with=" ")
    def elo_add(self, _, args):
        """
        Add a player
        """
        args = [arg for arg in args if arg]
        if len(args) != 1:
            return "Just name a player"
        player = args[0]
        if player in self.get_players():
            return "this player already exists"
        self.add_players(player)
        return f"Player {player} added"

    @botcmd(split_args_with=" ")
    def elo_remove(self, _, args):
        """
        Remove a player
        """
        args = [arg for arg in args if arg]
        if len(args) != 1:
            return "Just name a player"
        player = args[0]
        if player not in self.get_players():
            return "this player doesn't exist..."
        self.remove_players(player)
        return f"Player {player} removed"

    @botcmd(split_args_with=" ")
    def elo_match(self, _, args):
        """
        record a match result
        Syntax : !elo match player1 player2 winner
        """
        args = [arg for arg in args if arg]
        if len(args) != 3:
            return "Syntax : !elo match player1 player2 winner"

        players = self.get_players()
        for player in args:
            if player not in players:
                return f"Unknown player {player}"
        p1, p2, winner = args
        if p1 == p2:
            return "Really?... Sorry.. Can't play against yourself (dah...)."
        if winner not in (p1, p2):
            return "The winner of the match did not play ?!"
        loser = p1 if winner == p2 else p2
        (winner_oldrank, winner_rank), (loser_oldrank, loser_rank) = self.add_game_result(winner, loser)
        return (
            f"Game added {winner} won against {loser}.\n"
            f"{winner:>10} {int(winner_oldrank):4d} -> {int(winner_rank):4d}\n"
            f"{loser:>10} {int(loser_oldrank):4d} -> {int(loser_rank):4d}"
        )

    @botcmd
    def elo_stats(self, _, args):
        """
        Returns the current players statistics.
        """
        games = self.get_games()
        if not games:
            return "No stats yet."

        stats = {}
        self.log.info("%s", games)
        for winner, loser, played_at in games:
            if winner in stats:
                stats[winner]["wins"] += 1
                stats[winner]["last_game"] = played_at
            else:
                stats[winner] = {"wins": 1, "losses": 0, "first_game": played_at, "last_game": played_at}

            if loser in stats:
                stats[loser]["losses"] += 1
                stats[loser]["last_game"] = played_at
            else:
                stats[loser] = {"wins": 0, "losses": 1, "first_game": played_at, "last_game": played_at}
        results = sorted(stats.items(), key=lambda result: result[1]["losses"] - result[1]["wins"])
        rows = [
            f"{player:>10}  {data['wins']:10d} {data['losses']:10d}"
            f"           [{data['first_game']}/{data['last_game']}]"
            for player, data in results
        ]
        return "    Player        wins      losses          first/last\n" + "\n".join(rows)

    @botcmd
    def elo_rankings(self, _, args):
        """Printout the current elo rankings"""
        players = self.get_players()
        if not players:
            return "No players yet."
        rankings = sorted(((rank, player) for player, rank in players.items()), reverse=True)
        return "\n".join(
            f"{i:02d} - {player:>9} [{int(rank):4d}]" for i, (rank, player) in enumerate(rankings, start=1)
        )

    @botcmd
    def elim_cancel(self, _, args):
        """Cancel the current direct elimination tournament"""
        self["round"] = None
        return "Tournament cancelled"

    def elim_pairings(self, players):
        players.sort(reverse=True)

        head = 1
        tail = len(players) - 2

        while head < tail:
            players[head], players[tail] = players[tail], players[head]
            head += 2
            tail -= 2
        return list(zip(players[0::2], players[1::2]))

    @botcmd(split_args_with=" ")
    def elim_start(self, _, args):
        """Start a direct elimination tournament amongst the players
        optionally give as parameter all the players participating to it
        """
        args = [arg for arg in args if arg]
        if self.get("round", None) is not None:
            return "Sorry a tournament is already going, use !elim cancel to cancel it"
        if len(args) < 4:
            return "There are less than 4 people, what is the point of this tournament ?"
        players = self.get_players()
        selected_players = []
        for player in args:
            if player not in players:
                return f"Unknown player {player}"
            selected_players.append((players[player], player))  # add the tuple rank + name

        nb_players = len(selected_players)
        selected_players.extend([(0, "bye")] * (2 ** ceil(log2(nb_players)) - nb_players))

        rounds = [self.elim_pairings(selected_players)]

        while len(rounds[-1]) != 1:
            rounds.append([None] * (len(rounds[-1]) // 2))
        self["round"] = rounds

        return "\n".join(f"{p1!s:>10} vs {p2!s:>10}" for p1, p2 in self["round"][0])
