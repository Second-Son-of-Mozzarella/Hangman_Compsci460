import json
import unittest
from unittest.mock import Mock, patch

from Server.Const.Shared import (
    CLIENT_STATE_MAIN_MENU,
    GAME_MODE_SOLO,
    GAME_MODE_VS,
    MAIN_MENU_CREATE_GAME,
)
from Server.GUI.gui_client import build_request_body, load_command_metadata
from Server.Main.Class.Game import Game, GameSettings
from Server.Main.Handle.Main import _game_settings_from_request
import Server.Main.Handle.Main as MainHandler
import Server.Main.Handle.Lobby as LobbyHandler
import Server.Util.Helper.PlayerHelper as PlayerHelper
from Server.Util.RequestUtil import (
    R_MISSING_KEY_ARR,
    R_VAL_TYPE_ARR,
    validate_body,
)
from client.connection import make_request


class ClientGameSettingsTests(unittest.TestCase):
    def setUp(self):
        self.command = load_command_metadata()["actions"][
            (CLIENT_STATE_MAIN_MENU, MAIN_MENU_CREATE_GAME)
        ]

    def test_gui_settings_are_sent_and_applied_to_game(self):
        body = build_request_body(
            self.command,
            {
                "Mode": "VS",
                "Visibility": "Private",
                "MaxPlayers": "4",
                "StartingLives": "8",
                "MinWordLength": "4",
                "MaxWordLength": "18",
            },
        )

        self.assertEqual(body["Mode"], GAME_MODE_VS)
        self.assertEqual(body["Visibility"], 0)
        settings = _game_settings_from_request(GAME_MODE_VS, body)
        self.assertFalse(settings.get_is_visible())
        self.assertEqual(settings.get_player_count()["Max"], 4)
        self.assertEqual(settings.get_guesser_life(), 8)
        self.assertEqual(settings.get_word_length(), {"Min": 4, "Max": 18})

    def test_solo_mode_forces_private_single_player_settings(self):
        body = build_request_body(
            self.command,
            {
                "Mode": "Solo",
                "Visibility": "Public",
                "MaxPlayers": "6",
                "StartingLives": "6",
                "MinWordLength": "3",
                "MaxWordLength": "15",
            },
        )

        settings = _game_settings_from_request(GAME_MODE_SOLO, body)
        self.assertFalse(settings.get_is_visible())
        self.assertEqual(settings.get_player_count(), {"Min": 1, "Max": 1})

    def test_cli_request_preserves_settings_for_the_server(self):
        request = make_request(
            "MainMenu",
            "NewGame",
            {
                "Mode": "vs",
                "Visibility": 0,
                "MaxPlayers": 4,
                "StartingLives": 8,
                "MinWordLength": 4,
                "MaxWordLength": 18,
            },
        )
        body = json.loads(request.split(b"\n", 1)[1])

        self.assertEqual(body["Mode"], GAME_MODE_VS)
        settings = _game_settings_from_request(GAME_MODE_VS, body)
        self.assertFalse(settings.get_is_visible())
        self.assertEqual(settings.get_player_count()["Max"], 4)
        self.assertEqual(settings.get_guesser_life(), 8)
        self.assertEqual(settings.get_word_length(), {"Min": 4, "Max": 18})

    def test_create_game_settings_pass_body_validation(self):
        body = {
            "Mode": GAME_MODE_VS,
            "Visibility": 0,
            "MaxPlayers": 4,
            "StartingLives": 8,
            "MinWordLength": 4,
            "MaxWordLength": 18,
        }

        with patch("Server.Util.RequestUtil.log"):
            result = validate_body(MAIN_MENU_CREATE_GAME, body)

        self.assertEqual(result[R_MISSING_KEY_ARR], [])
        self.assertEqual(result[R_VAL_TYPE_ARR], [])

    def test_settings_accept_in_range_boundaries(self):
        for visibility in (0, 1):
            for max_players in (2, 6):
                for starting_lives in (1, 100):
                    with self.subTest(
                        visibility=visibility,
                        max_players=max_players,
                        starting_lives=starting_lives,
                    ):
                        settings = _game_settings_from_request(
                            GAME_MODE_VS,
                            {
                                "Visibility": visibility,
                                "MaxPlayers": max_players,
                                "StartingLives": starting_lives,
                                "MinWordLength": 1,
                                "MaxWordLength": 100,
                            },
                        )
                        self.assertEqual(
                            settings.get_is_visible(),
                            visibility == 1,
                        )
                        self.assertEqual(
                            settings.get_player_count()["Max"],
                            max_players,
                        )
                        self.assertEqual(
                            settings.get_guesser_life(),
                            starting_lives,
                        )

    def test_settings_reject_out_of_range_values(self):
        invalid_settings = (
            {"Visibility": 2},
            {"MaxPlayers": 1},
            {"MaxPlayers": 7},
            {"StartingLives": 0},
            {"StartingLives": 101},
            {"MinWordLength": 0},
            {"MinWordLength": 5, "MaxWordLength": 4},
            {"MaxWordLength": 101},
        )

        for body in invalid_settings:
            with self.subTest(body=body):
                with self.assertRaises(ValueError):
                    _game_settings_from_request(GAME_MODE_VS, body)

    def test_gui_rejects_non_integer_settings(self):
        with self.assertRaisesRegex(ValueError, "MaxPlayers must be an integer"):
            build_request_body(
                self.command,
                {
                    "Mode": "VS",
                    "Visibility": "Public",
                    "MaxPlayers": "four",
                    "StartingLives": "6",
                    "MinWordLength": "3",
                    "MaxWordLength": "15",
                },
            )

    def test_create_game_passes_client_settings_into_game_factory(self):
        body = {
            "Visibility": 0,
            "MaxPlayers": 4,
            "StartingLives": 8,
            "MinWordLength": 4,
            "MaxWordLength": 18,
        }
        client = Mock()

        with (
            patch.object(
                MainHandler.GameHelper,
                "generate_unique_game_code",
                return_value="settings-test",
            ),
            patch.object(
                MainHandler.Game,
                "game_factory",
                return_value=object(),
            ) as game_factory,
            patch.object(MainHandler.Services.Game, "save"),
            patch.object(MainHandler.Games, "add_game"),
            patch.object(MainHandler.ClientHelper, "update_game_code"),
            patch.object(MainHandler.ClientHelper, "send"),
            patch.object(MainHandler.ClientHelper, "update_state"),
            patch.object(MainHandler, "log"),
        ):
            MainHandler._action_create_game(client, GAME_MODE_VS, body)

        settings = game_factory.call_args.kwargs["settings"]
        self.assertFalse(settings.get_is_visible())
        self.assertEqual(settings.get_player_count()["Max"], 4)
        self.assertEqual(settings.get_guesser_life(), 8)
        self.assertEqual(settings.get_word_length(), {"Min": 4, "Max": 18})

    def test_starting_lives_apply_to_players_at_game_start(self):
        class Client:
            def get_username(self):
                return "life-test"

        settings = GameSettings.game_settings_factory(
            GAME_MODE_SOLO,
            guesserLife=9,
        )
        game = Game.game_factory(
            Client(),
            "life-test",
            GAME_MODE_SOLO,
            settings=settings,
        )
        player = game.get_host_safe()

        with (
            patch.object(LobbyHandler.GameHelper, "randomize_players"),
            patch.object(
                LobbyHandler.GameHelper,
                "mode",
                return_value={"Code": GAME_MODE_SOLO},
            ),
            patch.object(LobbyHandler.GameHelper, "players", return_value=[player]),
            patch.object(LobbyHandler.GameHelper, "min_players", return_value=1),
            patch.object(LobbyHandler.GameHelper, "max_players", return_value=1),
            patch.object(
                LobbyHandler.GameHelper,
                "generate_secret_word",
                return_value="cat",
            ),
            patch.object(LobbyHandler.GameHelper, "set_secret_word"),
            patch.object(LobbyHandler.GameHelper, "update_game_state"),
            patch.object(LobbyHandler.GameHelper, "set_active_players"),
            patch.object(LobbyHandler.GameHelper, "randomize_active_players"),
            patch.object(LobbyHandler.GameHelper, "update_player_state_all"),
            patch.object(LobbyHandler.Services.Game, "start"),
            patch.object(LobbyHandler, "log"),
        ):
            self.assertTrue(LobbyHandler._start_game(game, player.get_client_safe()))

        self.assertEqual(PlayerHelper.life(player), 9)
        self.assertEqual(PlayerHelper.default_life(player), 9)
