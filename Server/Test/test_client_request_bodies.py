import unittest
from unittest.mock import patch

from Server.Const.Server import GAME_MODE_VS
from Server.Const.Shared import (
    GAME_SET_GUESS,
    GAME_SET_WORD,
    GLOBAL_MSG_LOBBY,
    MAIN_MENU_CREATE_GAME,
    MAIN_MENU_JOIN_GAME,
    USER_LOGIN_TMP,
)
import Server.Main.Handle.Main as MainHandler
import Server.Util.RequestUtil as RequestUtil


class ClientRequestBodyTests(unittest.TestCase):
    valid_requests = (
        (USER_LOGIN_TMP, {"Username": "player-one"}, "Username"),
        (MAIN_MENU_CREATE_GAME, {"Mode": GAME_MODE_VS}, "Mode"),
        (MAIN_MENU_JOIN_GAME, {"Code": "ABC123"}, "Code"),
        (GLOBAL_MSG_LOBBY, {"Message": "hello"}, "Message"),
        (GAME_SET_WORD, {"Word": "hangman"}, "Word"),
        (GAME_SET_GUESS, {"Guess": "a"}, "Guess"),
    )

    invalid_values = (
        (USER_LOGIN_TMP, {"Username": 123}, "Username"),
        (MAIN_MENU_CREATE_GAME, {"Mode": "not-a-mode"}, "Mode"),
        (MAIN_MENU_JOIN_GAME, {"Code": 123}, "Code"),
        (GLOBAL_MSG_LOBBY, {"Message": 123}, "Message"),
        (GAME_SET_WORD, {"Word": 123}, "Word"),
        (GAME_SET_GUESS, {"Guess": 123}, "Guess"),
    )

    def validate(self, action, body):
        with patch.object(RequestUtil, "log"):
            return RequestUtil.validate_body(action, body)

    def test_valid_client_payloads_pass_required_field_validation(self):
        for action, body, _ in self.valid_requests:
            with self.subTest(action=action):
                result = self.validate(action, body)
                self.assertEqual(result[RequestUtil.R_MISSING_KEY_ARR], [])
                self.assertEqual(result[RequestUtil.R_VAL_TYPE_ARR], [])

    def test_missing_required_client_inputs_are_rejected(self):
        for action, _, required_key in self.valid_requests:
            with self.subTest(action=action):
                result = self.validate(action, {})
                self.assertEqual(
                    [item["Key"] for item in result[RequestUtil.R_MISSING_KEY_ARR]],
                    [required_key],
                )
                self.assertEqual(result[RequestUtil.R_VAL_TYPE_ARR], [])

    def test_client_inputs_with_wrong_types_are_rejected(self):
        for action, body, expected_key in self.invalid_values:
            with self.subTest(action=action):
                result = self.validate(action, body)
                self.assertEqual(result[RequestUtil.R_MISSING_KEY_ARR], [])
                self.assertEqual(
                    [item["Key"] for item in result[RequestUtil.R_VAL_TYPE_ARR]],
                    [expected_key],
                )

    def test_create_game_rejects_unsupported_numeric_mode(self):
        client = object()

        with (
            patch.object(MainHandler.ClientHelper, "send_err") as send_err,
            patch.object(MainHandler, "log"),
        ):
            MainHandler.handle(
                client,
                MAIN_MENU_CREATE_GAME,
                None,
                {"Mode": 999},
            )

        send_err.assert_called_once()
