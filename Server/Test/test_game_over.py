import unittest
from unittest.mock import patch

from Server.Const.ResponseCodes import CAST_GAME_OVER
from Server.Const.Server import GAME_ROLE_GUESSER, GAME_ROLE_HOST
from Server.Const.Shared import GAME_MODE_VS
from Server.Main.Class.Player import Player
import Server.Main.Handle.Game as GameHandler
import Server.Util.Helper.PlayerHelper as PlayerHelper


class StubClient:
    def __init__(self, client_id, username):
        self.client_id = client_id
        self.username = username

    def get_id(self):
        return self.client_id

    def get_username(self):
        return self.username


class StubGame:
    def __init__(self, players):
        self.players = players

    def get_players_safe(self):
        return self.players

    def get_game_mode_safe(self):
        return GAME_MODE_VS


def make_player(client_id, username, role, guess_count, solved):
    player = Player(StubClient(client_id, username))
    PlayerHelper.set_role(player, role)
    PlayerHelper.set_guesses(
        player,
        [{"Letter": letter, "Pos": []} for letter in "abcdef"[:guess_count]],
    )
    PlayerHelper.set_winner(player, solved)
    return player


class VsGameOverTest(unittest.TestCase):
    def game_over_info(self, players):
        return GameHandler._format_game_over_player_info(StubGame(players))

    def test_least_guess_successful_guesser_wins(self):
        host = make_player("host", "host", GAME_ROLE_HOST, 0, False)
        slower_guesser = make_player("slow", "slow", GAME_ROLE_GUESSER, 4, True)
        faster_guesser = make_player("fast", "fast", GAME_ROLE_GUESSER, 3, True)
        unsolved_guesser = make_player("unsolved", "unsolved", GAME_ROLE_GUESSER, 1, False)
        min_guess, player_info = self.game_over_info(
            [host, slower_guesser, faster_guesser, unsolved_guesser]
        )

        winners = {
            entry["Name"] for entry in player_info if entry["Winner"]
        }
        self.assertEqual(winners, {"fast"})

        response = {}
        with patch.object(GameHandler.ClientHelper, "send"):
            GameHandler._send_game_over_response(
                faster_guesser,
                response,
                player_info,
                min_guess,
                "test",
                "fast",
                CAST_GAME_OVER,
            )
        self.assertTrue(response["Won"])
        self.assertFalse(
            next(player for player in response["Players"] if player["Name"] == "host")["Winner"]
        )

    def test_host_wins_when_no_guesser_solves_the_word(self):
        host = make_player("host", "host", GAME_ROLE_HOST, 0, False)
        guesser = make_player("guesser", "guesser", GAME_ROLE_GUESSER, 5, False)
        min_guess, player_info = self.game_over_info([host, guesser])

        winners = {
            entry["Name"] for entry in player_info if entry["Winner"]
        }
        self.assertEqual(winners, {"host"})

        response = {}
        with patch.object(GameHandler.ClientHelper, "send"):
            GameHandler._send_game_over_response(
                host,
                response,
                player_info,
                min_guess,
                "test",
                "host",
                CAST_GAME_OVER,
            )
        self.assertTrue(response["Won"])
        self.assertFalse(response["Players"][0]["Winner"])


if __name__ == "__main__":
    unittest.main()
