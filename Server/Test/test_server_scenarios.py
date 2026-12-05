import copy
import unittest
from collections import defaultdict
from unittest.mock import patch

from Server.Const.ResponseCodes import (
    CAST_GAME_START,
    CAST_GAME_OVER,
    CAST_PLAYER_READY_UP,
    CAST_PLAYER_LEFT,
    CAST_RETURN_TO_LOBBY,
    RES_ERR_GAME_CODE_NOT_FOUND,
    RES_ERR_GAME_FULL,
    RES_ERR_GAME_INVALID,
    RES_ERR_GUESS_INVALID,
    RES_ERR_INVALID_WORD,
    RES_ERR_INVALID_GAME_STATE,
    RES_ERR_NO_VALID_GAMES,
    RES_ERROR_NOT_ACTIVE_PLAYER,
    RESP_OK_GAME_ACTION,
    RESP_OK_MAIN_MENU,
    RES_OK_LOBBY_READY_UP_WAIT,
    RES_OK_FORCE_START_GAME,
)
from Server.Const.Server import (
    GAME_SET_GUESS,
    GAME_ROLE_GUESSER,
    GAME_ROLE_HOST,
    GAME_STATE_GUESSER,
    GAME_STATE_INACTIVE,
    GAME_STATE_SELECTOR,
)
from Server.Const.Shared import (
    CLIENT_STATE_GAME,
    CLIENT_STATE_LOBBY,
    CLIENT_STATE_MAIN_MENU,
    GAME_MODE_DUAL,
    GAME_MODE_SOLO,
    GAME_MODE_VS,
)
from Server.Main.Class.Game import Game, GameSettings
from Server.Main.Class.Player import Player
import Server.Main.Handle.Game as GameHandler
import Server.Main.Handle.Lobby as LobbyHandler
import Server.Main.Handle.Main as MainHandler
import Server.Main.Handle.Think as ThinkHandler
import Server.Util.Helper.ClientHelper as ClientHelper
import Server.Util.Helper.GameHelper as GameHelper
import Server.Util.Helper.PlayerHelper as PlayerHelper
import Server.Util.LeaveUtil as LeaveUtil
import Server.Util.RequestUtil as RequestUtil


class ScenarioClient:
    def __init__(self, client_id, username=None):
        self.client_id = str(client_id)
        self.username = username or self.client_id
        self.addr = ("127.0.0.1", 0)
        self.state = CLIENT_STATE_MAIN_MENU
        self.game_code = None

    def get_id(self):
        return self.client_id

    def get_username(self):
        return self.username

    def get_curr_state(self):
        return self.state

    def set_curr_state(self, state):
        self.state = state

    def get_curr_game_safe(self):
        return self.game_code

    def set_curr_game_safe(self, game_code):
        self.game_code = game_code


class ServerScenarioTests(unittest.TestCase):
    def setUp(self):
        self.messages = defaultdict(list)
        self._send_patch = patch.object(
            ClientHelper, "send", side_effect=self._record_send
        )
        self._send_err_patch = patch.object(
            ClientHelper, "send_err", side_effect=self._record_error
        )
        self._send_patch.start()
        self._send_err_patch.start()
        self.addCleanup(self._send_patch.stop)
        self.addCleanup(self._send_err_patch.stop)
        self.client_number = 0

    def _record_send(self, client, code, body=None, msg=None):
        self.messages[client.get_id()].append({
            "Code": code,
            "Body": copy.deepcopy(body) if body is not None else {},
            "Message": msg,
        })
        return client

    def _record_error(self, client, code, msg=None, body=None):
        self.messages[client.get_id()].append({
            "Code": code,
            "Body": copy.deepcopy(body) if body is not None else {},
            "Message": msg,
        })
        return client

    def new_client(self, username=None):
        self.client_number += 1
        return ScenarioClient(f"client-{self.client_number}", username)

    def make_game(self, guesser_count=1, mode=GAME_MODE_VS, code="test-game"):
        host_client = self.new_client("host")
        host = Player.player_factory(host_client)
        PlayerHelper.set_role(host, GAME_ROLE_HOST)
        game = Game(
            code,
            mode,
            GameSettings.game_settings_factory(mode),
            host,
            GAME_STATE_SELECTOR,
        )
        guessers = []
        for index in range(guesser_count):
            client = self.new_client(f"guesser-{index + 1}")
            player = Player.player_factory(client)
            PlayerHelper.set_role(player, GAME_ROLE_GUESSER)
            game.add_player_safe(player)
            guessers.append(player)

        for player in GameHelper.players(game):
            client = PlayerHelper.client(player)
            client.set_curr_state(CLIENT_STATE_GAME)
            client.set_curr_game_safe(code)
        GameHelper.set_active_players(game, [host])
        return game, host, guessers

    def set_guessing(self, game, guessers, word="test"):
        GameHelper.update_game_state(game, GAME_STATE_GUESSER)
        GameHelper.set_secret_word(game, word)
        GameHelper.set_active_players(game, guessers)

    def last_message(self, client, code=None):
        messages = self.messages[client.get_id()]
        if code is None:
            return messages[-1]
        return next(message for message in reversed(messages) if message["Code"] == code)

    def test_force_start_acknowledgement_uses_success_response_code(self):
        game, host, _ = self.make_game()
        client = PlayerHelper.client(host)

        with patch.object(LobbyHandler, "_broadcast_game_start"):
            LobbyHandler._action_host_start_game(client, game)

        response_code = self.last_message(client)["Code"]
        self.assertEqual(response_code, RES_OK_FORCE_START_GAME)
        self.assertGreaterEqual(response_code, 200)
        self.assertLess(response_code, 300)

    # Main menu cases

    def test_random_game_with_no_open_games_returns_no_valid_games(self):
        with patch.object(GameHelper.Games, "get_open_games_codes_safe", return_value=[]):
            self.assertIsNone(GameHelper.get_random_game())
            client = self.new_client()
            MainHandler._action_random_game(client)

        self.assertEqual(self.last_message(client)["Code"], RES_ERR_NO_VALID_GAMES)
        self.assertEqual(len(self.messages[client.get_id()]), 1)

    def test_random_game_with_open_game_joins_it(self):
        game, _, _ = self.make_game(guesser_count=0)
        client = self.new_client("random-joiner")
        with patch.object(MainHandler.GameHelper, "get_random_game", return_value=game):
            MainHandler._action_random_game(client)

        self.assertEqual(self.last_message(client)["Code"], RESP_OK_MAIN_MENU)
        self.assertEqual(len(GameHelper.players(game)), 2)
        self.assertEqual(client.get_curr_state(), CLIENT_STATE_LOBBY)

    def test_view_games_with_no_public_games_returns_empty_list(self):
        client = self.new_client()
        with patch.object(MainHandler.Games, "copy_games_safe", return_value={}):
            MainHandler._action_view_games(client)

        response = self.last_message(client, RESP_OK_MAIN_MENU)
        self.assertEqual(response["Body"]["Games"], [])

    def test_view_games_returns_only_open_public_games(self):
        open_game, _, _ = self.make_game(guesser_count=0, code="open-game")
        private_game, _, _ = self.make_game(guesser_count=0, code="private-game")
        private_game.get_settings_safe().set_is_visible(False)
        full_game, _, _ = self.make_game(guesser_count=5, code="full-game")
        started_game, _, started_guessers = self.make_game(
            guesser_count=1, code="started-game"
        )
        self.set_guessing(started_game, started_guessers)
        client = self.new_client()
        games = {
            "open-game": open_game,
            "private-game": private_game,
            "full-game": full_game,
            "started-game": started_game,
        }

        with patch.object(MainHandler.Games, "copy_games_safe", return_value=games):
            MainHandler._action_view_games(client)

        response = self.last_message(client, RESP_OK_MAIN_MENU)
        self.assertEqual(
            [entry["Code"] for entry in response["Body"]["Games"]],
            ["open-game"],
        )

    def test_full_game_join_is_rejected_without_changing_client_state(self):
        game, _, _ = self.make_game(guesser_count=5)
        client = self.new_client("too-late")

        with patch.object(MainHandler.GameHelper, "get_game", return_value=game):
            MainHandler._action_join_game(client, {"Code": "test-game"})

        self.assertEqual(self.last_message(client)["Code"], RES_ERR_GAME_FULL)
        self.assertEqual(client.get_curr_state(), CLIENT_STATE_MAIN_MENU)
        self.assertNotIn(client, [PlayerHelper.client(p) for p in GameHelper.players(game)])

    def test_private_game_join_is_rejected_without_changing_client_state(self):
        game, _, _ = self.make_game(guesser_count=0)
        game.get_settings_safe().set_is_visible(False)
        client = self.new_client("private-joiner")

        with patch.object(MainHandler.GameHelper, "get_game", return_value=game):
            MainHandler._action_join_game(client, {"Code": "test-game"})

        self.assertEqual(
            self.last_message(client)["Code"], RES_ERR_GAME_CODE_NOT_FOUND
        )
        self.assertEqual(client.get_curr_state(), CLIENT_STATE_MAIN_MENU)

    def test_started_game_join_is_rejected_without_changing_client_state(self):
        game, _, guessers = self.make_game(guesser_count=1)
        self.set_guessing(game, guessers)
        client = self.new_client("started-game-joiner")

        with patch.object(MainHandler.GameHelper, "get_game", return_value=game):
            MainHandler._action_join_game(client, {"Code": "test-game"})

        self.assertEqual(
            self.last_message(client)["Code"], RES_ERR_INVALID_GAME_STATE
        )
        self.assertEqual(client.get_curr_state(), CLIENT_STATE_MAIN_MENU)
        self.assertNotIn(client, [PlayerHelper.client(p) for p in GameHelper.players(game)])

    def test_invalid_join_code_returns_game_not_found(self):
        client = self.new_client()
        with patch.object(MainHandler.GameHelper, "get_game", return_value=None):
            MainHandler._action_join_game(client, {"Code": "missing"})

        self.assertEqual(self.last_message(client)["Code"], RES_ERR_GAME_INVALID)

    def test_valid_join_code_adds_client_and_sets_lobby_state(self):
        game, _, _ = self.make_game(guesser_count=0, code="joinable")
        client = self.new_client("joiner")
        with patch.object(MainHandler.GameHelper, "get_game", return_value=game):
            MainHandler._action_join_game(client, {"Code": "joinable"})

        response = self.last_message(client, RESP_OK_MAIN_MENU)
        self.assertEqual(response["Body"]["GameCode"], "joinable")
        self.assertEqual(client.get_curr_state(), CLIENT_STATE_LOBBY)
        self.assertEqual(client.get_curr_game_safe(), "joinable")
        self.assertEqual(len(GameHelper.players(game)), 2)

    def test_create_game_response_includes_joinable_lobby_code(self):
        client = self.new_client("creator")
        with patch.object(
            MainHandler.GameHelper,
            "generate_unique_game_code",
            return_value="created-game",
        ):
            with patch.object(MainHandler.Games, "add_game"):
                MainHandler._action_create_game(client, GAME_MODE_VS)

        response = self.last_message(client, RESP_OK_MAIN_MENU)
        self.assertEqual(response["Body"]["LobbyCode"], "created-game")

    def test_game_start_broadcast_contains_json_serializable_player_names(self):
        game, host, guessers = self.make_game(2)
        players = GameHelper.players(game)
        for player, role in zip(
            players, (GAME_ROLE_HOST, GAME_ROLE_GUESSER, GAME_ROLE_GUESSER)
        ):
            PlayerHelper.set_role(player, role)

        LobbyHandler._broadcast_game_start(game)

        for player in players:
            player_client = PlayerHelper.client(player)
            message = self.last_message(player_client, CAST_GAME_START)
            body = message["Body"]
            serialized = RequestUtil.format(CAST_GAME_START, body)

            expected_names = [
                PlayerHelper.name(other_player)
                for other_player in players
                if other_player != player
            ]
            self.assertEqual(body["Players"], expected_names)
            self.assertEqual(body["Role"], PlayerHelper.role(player))
            self.assertIn('"Players":', serialized)

    def test_game_start_broadcast_includes_game_mode(self):
        for mode, mode_name in (
            (GAME_MODE_VS, "vs"),
            (GAME_MODE_DUAL, "dual"),
            (GAME_MODE_SOLO, "solo"),
        ):
            with self.subTest(mode=mode_name):
                game, _, _ = self.make_game(mode=mode)
                LobbyHandler._broadcast_game_start(game)

                for player in GameHelper.players(game):
                    message = self.last_message(
                        PlayerHelper.client(player), CAST_GAME_START
                    )
                    self.assertEqual(message["Body"]["Mode"], mode_name)

    def test_ready_up_broadcast_uses_broadcast_code_range(self):
        game, host, guessers = self.make_game(2)
        host_client = PlayerHelper.client(host)

        LobbyHandler._action_ready_up(host_client, game)

        self.assertEqual(
            self.last_message(host_client)["Code"],
            RES_OK_LOBBY_READY_UP_WAIT,
        )
        for player in guessers:
            message = self.last_message(
                PlayerHelper.client(player), CAST_PLAYER_READY_UP
            )
            self.assertGreaterEqual(message["Code"], 300)
            self.assertLess(message["Code"], 400)

    # Two-player VS cases

    def test_two_player_selector_wins_when_guesser_never_solves_word(self):
        game, host, guessers = self.make_game(1)
        guesser = guessers[0]
        self.set_guessing(game, guessers)

        for letter in "abcdf":
            GameHandler._guess_letter(
                PlayerHelper.client(guesser), game, guesser, {"Guess": letter}
            )

        guesser_result = self.last_message(
            PlayerHelper.client(guesser), RESP_OK_GAME_ACTION
        )["Body"]
        host_result = self.last_message(
            PlayerHelper.client(host), CAST_GAME_OVER
        )["Body"]
        self.assertFalse(guesser_result["Won"])
        self.assertTrue(host_result["Won"])

    def test_two_player_guesser_wins_by_solving_word(self):
        game, host, guessers = self.make_game(1)
        guesser = guessers[0]
        GameHandler._set_word(
            PlayerHelper.client(host), game, host, {"Word": "test"}
        )

        for letter in "tes":
            GameHandler._guess_letter(
                PlayerHelper.client(guesser), game, guesser, {"Guess": letter}
            )

        guesser_result = self.last_message(
            PlayerHelper.client(guesser), RESP_OK_GAME_ACTION
        )["Body"]
        host_result = self.last_message(
            PlayerHelper.client(host), CAST_GAME_OVER
        )["Body"]
        self.assertTrue(guesser_result["WordGuessed"])
        self.assertTrue(guesser_result["Won"])
        self.assertTrue(
            next(
                player for player in host_result["Players"]
                if player["Name"] == "guesser-1"
            )["Winner"]
        )

    def test_uppercase_guess_is_normalized_and_counts_once(self):
        game, _, guessers = self.make_game(1)
        self.set_guessing(game, guessers)
        guesser = guessers[0]

        GameHandler._guess_letter(
            PlayerHelper.client(guesser), game, guesser, {"Guess": "T"}
        )

        self.assertEqual(PlayerHelper.guess_list(guesser)[0]["Letter"], "t")
        self.assertEqual(PlayerHelper.life(guesser), 5)

    def test_guess_after_game_over_is_rejected_without_mutating_player(self):
        game, _, guessers = self.make_game(1)
        guesser = guessers[0]
        client = PlayerHelper.client(guesser)
        GameHelper.set_secret_word(game, "test")
        self.set_guessing(game, guessers)
        for letter in "tes":
            GameHandler._guess_letter(
                client, game, guesser, {"Guess": letter}
            )
        previous_message_count = len(self.messages[client.get_id()])

        GameHandler.game_vs(
            client,
            guesser,
            game,
            GameHelper.state(game),
            GAME_SET_GUESS,
            {"Guess": "x"},
        )

        self.assertEqual(
            self.messages[client.get_id()][-1]["Code"],
            RES_ERROR_NOT_ACTIVE_PLAYER,
        )
        self.assertEqual(len(self.messages[client.get_id()]), previous_message_count + 1)
        self.assertEqual(PlayerHelper.guess_list(guesser), [])
        self.assertEqual(PlayerHelper.life(guesser), 5)

    def test_two_player_selector_leaves_before_choosing_word(self):
        game, host, guessers = self.make_game(1)
        LeaveUtil.client_leave(PlayerHelper.client(host), game)

        self.assertNotIn(host, GameHelper.players(game))
        self.assertEqual(GameHelper.players(game), guessers)
        self.assertIs(game.get_host_safe(), guessers[0])
        self.assertEqual(
            PlayerHelper.client(guessers[0]).get_curr_state(),
            CLIENT_STATE_LOBBY,
        )
        self.assertEqual(GameHelper.active_player_list(game), [])

    def test_two_player_selector_leaves_after_choosing_word(self):
        game, host, guessers = self.make_game(1)
        self.set_guessing(game, guessers)

        LeaveUtil.client_leave(PlayerHelper.client(host), game)

        self.assertNotIn(host, GameHelper.players(game))
        self.assertEqual(PlayerHelper.client(guessers[0]).get_curr_state(), CLIENT_STATE_LOBBY)
        self.assertEqual(GameHelper.state(game), GAME_STATE_INACTIVE)
        self.assertEqual(GameHelper.active_player_list(game), [])

    def test_two_player_guesser_leaves_and_host_returns_to_lobby(self):
        game, host, guessers = self.make_game(1)
        self.set_guessing(game, guessers)

        LeaveUtil.client_leave(PlayerHelper.client(guessers[0]), game)

        self.assertNotIn(guessers[0], GameHelper.players(game))
        self.assertEqual(PlayerHelper.client(host).get_curr_state(), CLIENT_STATE_LOBBY)
        self.assertEqual(GameHelper.state(game), GAME_STATE_INACTIVE)
        self.assertEqual(GameHelper.active_player_list(game), [])
        self.assertEqual(
            self.last_message(PlayerHelper.client(host))["Code"],
            CAST_RETURN_TO_LOBBY,
        )

    def test_nonletter_guess_is_rejected_without_changing_life(self):
        game, _, guessers = self.make_game(1)
        self.set_guessing(game, guessers)
        guesser = guessers[0]

        GameHandler._guess_letter(
            PlayerHelper.client(guesser), game, guesser, {"Guess": "1"}
        )

        self.assertEqual(self.last_message(PlayerHelper.client(guesser))["Code"], RES_ERR_GUESS_INVALID)
        self.assertEqual(PlayerHelper.life(guesser), 5)
        self.assertEqual(PlayerHelper.guess_list(guesser), [])

    def test_multiletter_guess_is_rejected_without_changing_life(self):
        game, _, guessers = self.make_game(1)
        self.set_guessing(game, guessers)
        guesser = guessers[0]

        GameHandler._guess_letter(
            PlayerHelper.client(guesser), game, guesser, {"Guess": "ab"}
        )

        self.assertEqual(self.last_message(PlayerHelper.client(guesser))["Code"], RES_ERR_GUESS_INVALID)
        self.assertEqual(PlayerHelper.life(guesser), 5)
        self.assertEqual(PlayerHelper.guess_list(guesser), [])

    def test_repeated_guess_is_rejected_without_losing_another_life(self):
        game, _, guessers = self.make_game(1)
        self.set_guessing(game, guessers)
        guesser = guessers[0]
        client = PlayerHelper.client(guesser)

        GameHandler._guess_letter(client, game, guesser, {"Guess": "a"})
        GameHandler._guess_letter(client, game, guesser, {"Guess": "a"})

        self.assertEqual(self.last_message(client)["Code"], RES_ERR_GUESS_INVALID)
        self.assertEqual(PlayerHelper.life(guesser), 4)
        self.assertEqual(len(PlayerHelper.guess_list(guesser)), 1)

    def test_selector_word_with_nonalphabetic_character_is_rejected(self):
        game, host, guessers = self.make_game(1)

        GameHandler._set_word(
            PlayerHelper.client(host), game, host, {"Word": "te$t"}
        )

        self.assertEqual(self.last_message(PlayerHelper.client(host))["Code"], RES_ERR_INVALID_WORD)
        self.assertEqual(GameHelper.state(game), GAME_STATE_SELECTOR)
        self.assertEqual(GameHelper.secret_word(game), "")
        self.assertEqual(GameHelper.active_player_list(game), [host])

    def test_empty_and_whitespace_words_are_rejected(self):
        for word in ("", "   ", "two words"):
            with self.subTest(word=word):
                game, host, _ = self.make_game(1, code="word-boundary")

                GameHandler._set_word(
                    PlayerHelper.client(host), game, host, {"Word": word}
                )

                self.assertEqual(
                    self.last_message(PlayerHelper.client(host))["Code"],
                    RES_ERR_INVALID_WORD,
                )
                self.assertEqual(GameHelper.state(game), GAME_STATE_SELECTOR)
                self.assertEqual(GameHelper.secret_word(game), "")

    def test_word_length_boundaries_are_enforced(self):
        game, host, _ = self.make_game(1, code="minimum-word")
        minimum = GameHelper.min_word_length(game)
        GameHandler._set_word(
            PlayerHelper.client(host), game, host, {"Word": "a" * minimum}
        )
        self.assertEqual(
            self.last_message(PlayerHelper.client(host))["Code"],
            RES_ERR_INVALID_WORD,
        )

        game, host, _ = self.make_game(1, code="maximum-word")
        maximum = GameHelper.max_word_length(game)
        GameHandler._set_word(
            PlayerHelper.client(host), game, host, {"Word": "a" * maximum}
        )
        self.assertEqual(
            self.last_message(PlayerHelper.client(host))["Code"],
            RES_ERR_INVALID_WORD,
        )

        for word_length in (minimum + 1, maximum - 1):
            with self.subTest(word_length=word_length):
                game, host, _ = self.make_game(1, code="valid-word")
                word = "a" * word_length
                GameHandler._set_word(
                    PlayerHelper.client(host), game, host, {"Word": word}
                )
                self.assertEqual(GameHelper.secret_word(game), word)

    def test_uppercase_word_is_stored_normalized_and_can_be_solved(self):
        game, host, guessers = self.make_game(1)
        guesser = guessers[0]

        GameHandler._set_word(
            PlayerHelper.client(host), game, host, {"Word": "TEST"}
        )
        self.assertEqual(GameHelper.secret_word(game), "test")

        for letter in "TES":
            GameHandler._guess_letter(
                PlayerHelper.client(guesser),
                game,
                guesser,
                {"Guess": letter},
            )

        result = self.last_message(
            PlayerHelper.client(guesser), RESP_OK_GAME_ACTION
        )["Body"]
        self.assertTrue(result["WordGuessed"])
        self.assertTrue(result["Won"])

    # Four-player VS cases

    def test_four_player_guessers_winning_with_equal_guesses_all_win(self):
        game, host, guessers = self.make_game(3)
        self.set_guessing(game, guessers)

        for guesser in guessers:
            for letter in "tes":
                GameHandler._guess_letter(
                    PlayerHelper.client(guesser), game, guesser, {"Guess": letter}
                )

        host_result = self.last_message(
            PlayerHelper.client(host), CAST_GAME_OVER
        )["Body"]
        self.assertFalse(host_result["Won"])
        winners = {
            player["Name"]
            for player in host_result["Players"]
            if player["Winner"]
        }
        self.assertEqual(winners, {"guesser-1", "guesser-2", "guesser-3"})

    def test_only_successful_guesser_with_fewer_guesses_wins(self):
        game, host, guessers = self.make_game(2)
        slower, faster = guessers
        self.set_guessing(game, guessers)

        for letter in "ates":
            GameHandler._guess_letter(
                PlayerHelper.client(slower), game, slower, {"Guess": letter}
            )
        for letter in "tes":
            GameHandler._guess_letter(
                PlayerHelper.client(faster), game, faster, {"Guess": letter}
            )

        host_result = self.last_message(
            PlayerHelper.client(host), CAST_GAME_OVER
        )["Body"]
        winners = {
            entry["Name"] for entry in host_result["Players"] if entry["Winner"]
        }
        self.assertEqual(winners, {"guesser-2"})

    def test_four_player_single_successful_guesser_wins(self):
        game, host, guessers = self.make_game(3)
        winner, *losers = guessers
        self.set_guessing(game, guessers)

        for letter in "tes":
            GameHandler._guess_letter(
                PlayerHelper.client(winner), game, winner, {"Guess": letter}
            )
        for loser in losers:
            for letter in "abcdf":
                GameHandler._guess_letter(
                    PlayerHelper.client(loser), game, loser, {"Guess": letter}
                )

        winner_result = self.last_message(
            PlayerHelper.client(winner), CAST_GAME_OVER
        )["Body"]
        host_result = self.last_message(
            PlayerHelper.client(host), CAST_GAME_OVER
        )["Body"]
        self.assertTrue(winner_result["Won"])
        self.assertFalse(host_result["Won"])

    def test_four_player_selector_wins_when_no_guesser_solves_word(self):
        game, host, guessers = self.make_game(3)
        self.set_guessing(game, guessers)

        for guesser in guessers:
            for letter in "abcdf":
                GameHandler._guess_letter(
                    PlayerHelper.client(guesser), game, guesser, {"Guess": letter}
                )

        host_result = self.last_message(
            PlayerHelper.client(host), CAST_GAME_OVER
        )["Body"]
        self.assertTrue(host_result["Won"])
        self.assertTrue(
            all(not player["Winner"] for player in host_result["Players"])
        )

    def test_four_player_guesser_leaves_while_other_guessers_are_active(self):
        game, _, guessers = self.make_game(3)
        self.set_guessing(game, guessers)
        leaving_guesser = guessers[0]

        LeaveUtil.client_leave(PlayerHelper.client(leaving_guesser), game)

        self.assertNotIn(leaving_guesser, GameHelper.players(game))
        self.assertEqual(GameHelper.active_player_list(game), guessers[1:])
        self.assertEqual(GameHelper.state(game), GAME_STATE_GUESSER)
        self.assertTrue(
            all(
                PlayerHelper.client(player).get_curr_state() == CLIENT_STATE_GAME
                for player in guessers[1:]
            )
        )

    def test_four_player_last_active_guesser_leaves_and_game_returns_to_lobby(self):
        game, host, guessers = self.make_game(3)
        last_active = guessers[-1]
        self.set_guessing(game, [last_active])
        for eliminated in guessers[:-1]:
            PlayerHelper.set_life(eliminated, 0)

        LeaveUtil.client_leave(PlayerHelper.client(last_active), game)

        self.assertEqual(GameHelper.state(game), GAME_STATE_INACTIVE)
        self.assertEqual(GameHelper.active_player_list(game), [])
        self.assertTrue(
            any(
                message["Code"] == CAST_GAME_OVER
                and message["Body"]["Won"]
                for message in self.messages[PlayerHelper.client(host).get_id()]
            )
        )
        self.assertTrue(
            any(
                message["Code"] == CAST_RETURN_TO_LOBBY
                for message in self.messages[PlayerHelper.client(host).get_id()]
            )
        )
        self.assertTrue(
            all(
                PlayerHelper.client(player).get_curr_state() == CLIENT_STATE_LOBBY
                for player in [host, *guessers[:-1]]
            )
        )

    def test_four_player_host_leaves_while_selecting_word(self):
        game, host, guessers = self.make_game(3)

        LeaveUtil.client_leave(PlayerHelper.client(host), game)

        self.assertNotIn(host, GameHelper.players(game))
        new_host = next(
            player for player in GameHelper.players(game)
            if PlayerHelper.role(player)["Code"] == GAME_ROLE_HOST
        )
        self.assertEqual(GameHelper.active_player_list(game), [new_host])
        self.assertEqual(GameHelper.state(game), GAME_STATE_SELECTOR)
        self.assertEqual(len(GameHelper.players(game)), 3)

    def test_four_player_host_leaves_after_word_is_selected(self):
        game, host, guessers = self.make_game(3)
        self.set_guessing(game, guessers)

        LeaveUtil.client_leave(PlayerHelper.client(host), game)

        self.assertNotIn(host, GameHelper.players(game))
        self.assertEqual(GameHelper.active_player_list(game), guessers)
        self.assertEqual(GameHelper.state(game), GAME_STATE_GUESSER)
        self.assertEqual(len(GameHelper.players(game)), 3)

    def test_repeated_leave_does_not_remove_other_players_or_repeat_broadcast(self):
        game, host, guessers = self.make_game(2)
        leaving_player = guessers[0]
        leaving_client = PlayerHelper.client(leaving_player)
        self.set_guessing(game, guessers)

        LeaveUtil.client_leave(leaving_client, game)
        LeaveUtil.client_leave(leaving_client, game)

        self.assertNotIn(leaving_player, GameHelper.players(game))
        self.assertEqual(len(GameHelper.players(game)), 2)
        host_left_events = [
            message for message in self.messages[PlayerHelper.client(host).get_id()]
            if message["Code"] == CAST_PLAYER_LEFT
        ]
        self.assertEqual(len(host_left_events), 1)

    def test_last_player_leave_removes_empty_game(self):
        game, host, _ = self.make_game(0)
        client = PlayerHelper.client(host)
        client.set_curr_state(CLIENT_STATE_GAME)

        with patch.object(LeaveUtil.Games, "remove_game_safe") as remove_game:
            LeaveUtil.client_leave(client, game)

        self.assertEqual(GameHelper.players(game), [])
        self.assertTrue(GameHelper.is_disbanded(game))
        self.assertEqual(client.get_curr_state(), CLIENT_STATE_MAIN_MENU)
        remove_game.assert_called_once_with(game)

    def test_unexpected_disconnect_cleans_up_active_guesser(self):
        game, host, guessers = self.make_game(2)
        disconnected_player = guessers[0]
        disconnected_client = PlayerHelper.client(disconnected_player)
        self.set_guessing(game, guessers)

        with patch.object(ThinkHandler.Games, "get_game_safe", return_value=game):
            ThinkHandler._cleanup_client(disconnected_client)

        self.assertNotIn(disconnected_player, GameHelper.players(game))
        self.assertEqual(GameHelper.active_player_list(game), [guessers[1]])
        self.assertEqual(disconnected_client.get_curr_state(), CLIENT_STATE_MAIN_MENU)
        self.assertEqual(PlayerHelper.client(host).get_curr_state(), CLIENT_STATE_GAME)

    def test_leave_during_final_guess_emits_one_game_over_and_resets_game(self):
        game, host, guessers = self.make_game(2)
        solver, leaving_player = guessers
        solver_client = PlayerHelper.client(solver)
        leaving_client = PlayerHelper.client(leaving_player)
        self.set_guessing(game, guessers, word="tea")
        original_send = self._record_send
        leave_started = False

        def send_and_leave(client, code, body=None, msg=None):
            nonlocal leave_started
            result = original_send(client, code, body, msg)
            if (
                not leave_started
                and client is solver_client
                and code == RESP_OK_GAME_ACTION
                and body.get("WordGuessed")
            ):
                leave_started = True
                LeaveUtil.client_leave(leaving_client, game)
            return result

        with patch.object(ClientHelper, "send", side_effect=send_and_leave):
            for letter in "tea":
                GameHandler._guess_letter(
                    solver_client, game, solver, {"Guess": letter}
                )

        host_game_over = [
            message for message in self.messages[PlayerHelper.client(host).get_id()]
            if message["Code"] == CAST_GAME_OVER
        ]
        solver_game_over = [
            message for message in self.messages[solver_client.get_id()]
            if message["Code"] == CAST_GAME_OVER
        ]
        self.assertEqual(len(host_game_over), 1)
        self.assertEqual(len(solver_game_over), 1)
        self.assertFalse(host_game_over[0]["Body"]["Won"])
        self.assertEqual(GameHelper.state(game), GAME_STATE_INACTIVE)
        self.assertEqual(GameHelper.active_player_list(game), [])
        self.assertTrue(
            all(
                PlayerHelper.client(player).get_curr_state() == CLIENT_STATE_LOBBY
                for player in (host, solver)
            )
        )

if __name__ == "__main__":
    unittest.main()
