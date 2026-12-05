
import json
import os
import re
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path

# Import shared constants used to communicate with the server.
from Server.Const.Shared import (
    CLIENT_STATE_GAME,
    CLIENT_STATE_LOGIN,
    GLOBAL_CLIENT_INFO,
    GLOBAL_LEAVE,
    GAME_INFO,
    GAME_MODE_DUAL,
    GAME_MODE_VS,
    GAME_SET_GUESS,
    GAME_SET_WORD,
    USER_LOGIN_TMP,
    LOBBY_START_GAME,
    MAIN_MENU_CREATE_GAME,
    MAIN_MENU_JOIN_GAME,
)

# Import game roles to verify that the server assigns them correctly.
from Server.Const.Server import (
    GAME_ROLE_GUESSER,
    GAME_ROLE_HOST,
    REQ_TYPE_GLOBAL,
)
from Server.Const.ResponseCodes import (
    CAST_PLAYER_JOIN,
    RESP_OK_GLOBAL,
    RES_OK_FORCE_START_GAME,
)


# Determine the project root containing the Server package.
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Server connection and timeout settings.
HOST = "localhost"
START_TIMEOUT = 10
MESSAGE_TIMEOUT = 5
SERVER_CONTROL_TOKEN = "test-server-control-token"


class WireClient:
    """Handles sending requests and receiving responses using the server's network protocol."""

    def __init__(self, sock):
        # Store the socket and configure how long receiving operations can wait.
        self.socket = sock
        self.socket.settimeout(MESSAGE_TIMEOUT)

        # Create a file-like object for reading incoming server messages.
        self.reader = sock.makefile("rb")

    def send(self, request_type, action, body):
        """Format and send a request to the server."""

        # Convert the request body into JSON bytes.
        body_bytes = json.dumps(body).encode("utf-8")

        # Create the message header containing the body size, request type, and action.
        header = (
            f"Size:{len(body_bytes)}\t"
            f"Type:{request_type}\t"
            f"Action:{action}\n"
        ).encode("utf-8")

        # Send the header followed by the JSON request body.
        self.socket.sendall(header + body_bytes)

    def receive(self):
        """Receive and decode a server response."""

        # Read the response header, which ends with a newline.
        header = self.reader.readline()

        # Raise an exception if the server closed the connection.
        if not header:
            raise ConnectionError("Server closed the client connection")

        # Decode the header and extract the response body size and response code.
        header_text = header.decode("utf-8").strip()
        size_match = re.search(r"Size:(\d+)", header_text)
        code_match = re.search(r"Code:(\d+)", header_text)

        # Verify that the response header contains the required information.
        if size_match is None or code_match is None:
            raise ValueError(f"Invalid server response header: {header_text!r}")

        # Determine how many bytes need to be read from the socket.
        body_size = int(size_match.group(1))

        # Read the response body, if one was included.
        body_bytes = self.reader.read(body_size) if body_size else b""

        # Verify that the entire response body was received.
        if len(body_bytes) != body_size:
            raise ConnectionError("Incomplete response body received")

        # Return the response code and decoded JSON body.
        return {
            "code": int(code_match.group(1)),
            "body": json.loads(body_bytes.decode("utf-8")) if body_bytes else {},
        }

    def close(self):
        """Close the reader and socket associated with this client."""

        self.reader.close()
        self.socket.close()


class ServerHangmanTest(unittest.TestCase):
    """Integration test that starts a server and tests a complete Hangman game."""

    @classmethod
    def setUpClass(cls):
        """Start the server once before running the test cases."""

        # Find an available port by temporarily binding a socket to port 0.
        # The operating system automatically selects an available port.
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as port_probe:
            port_probe.bind(("127.0.0.1", 0))
            cls.port = port_probe.getsockname()[1]

        # Copy the current environment and configure the server's host and port.
        environment = os.environ.copy()
        environment["SERVER_HOST"] = HOST
        environment["SERVER_PORT"] = str(cls.port)
        environment["SERVER_CONTROL_TOKEN"] = SERVER_CONTROL_TOKEN

        # Start the server as a separate process using the current Python interpreter.
        cls.server_process = subprocess.Popen(
            [sys.executable, "-m", "Server.Main.Server"],
            cwd=PROJECT_ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=environment,
        )

        # Wait until the server is ready to accept connections or the timeout expires.
        deadline = time.monotonic() + START_TIMEOUT

        while time.monotonic() < deadline:

            # Check whether the server process exited unexpectedly.
            if cls.server_process.poll() is not None:
                raise RuntimeError(
                    "Server exited before accepting clients. "
                    "Check that the configured server port is available."
                )

            # Attempt to connect to the server.
            candidate = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            candidate.settimeout(1)

            try:
                candidate.connect((HOST, cls.port))

            # If the connection fails, wait briefly and try again.
            except OSError:
                candidate.close()
                time.sleep(0.1)
                continue

            # Make sure the server did not exit immediately after accepting the connection.
            if cls.server_process.poll() is not None:
                candidate.close()
                raise RuntimeError(
                    "Could not start the test server on its assigned port."
                )

            # Release the readiness probe; each test creates its own clients.
            candidate.close()
            return

        # Stop the server if it did not become available before the timeout.
        cls.server_process.terminate()
        cls.server_process.wait(timeout=5)
        raise RuntimeError("Timed out waiting for the test server.")

    @classmethod
    def tearDownClass(cls):
        """Clean up the server process after all tests finish."""

        # Terminate the server process if it is still running.
        if cls.server_process.poll() is None:
            cls.server_process.terminate()

            try:
                # Give the server time to shut down normally.
                cls.server_process.wait(timeout=5)

            except subprocess.TimeoutExpired:
                # Force termination if the server does not shut down in time.
                cls.server_process.kill()
                cls.server_process.wait(timeout=5)

    def setUp(self):
        """Initialize the client collection before each test."""

        # Keep track of all client connections so they can be closed afterward.
        self.clients = []

    def tearDown(self):
        """Close all client connections after each test."""

        for client in self.clients:
            client.close()

    def _client(self, sock):
        """Create a WireClient and register it for cleanup."""

        client = WireClient(sock)
        self.clients.append(client)
        return client

    def _connect_client(self):
        """Connect a client to the test server and register it for cleanup."""

        return self._client(socket.create_connection(
            (HOST, self.port), timeout=MESSAGE_TIMEOUT
        ))

    def _expect(self, client, code):
        """Receive a response and verify that its response code matches the expected code."""

        message = client.receive()

        # Fail the test if the server returned an unexpected response code.
        self.assertEqual(message["code"], code, message)

        # Return the response body for additional assertions.
        return message["body"]

    def test_global_action_query_returns_available_actions(self):
        client = self._connect_client()
        client.send(CLIENT_STATE_LOGIN, USER_LOGIN_TMP, {"Username": "gui-query"})
        self._expect(client, 200)

        client.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        body = self._expect(client, RESP_OK_GLOBAL)

        self.assertIsInstance(body.get("Actions"), list)
        self.assertTrue(
            any(
                action["Type"] == REQ_TYPE_GLOBAL
                and action["Code"] == GLOBAL_CLIENT_INFO
                for action in body["Actions"]
            )
        )

    def test_leaving_single_player_lobby_returns_response_after_broadcast(self):
        client = self._connect_client()
        client.send(CLIENT_STATE_LOGIN, USER_LOGIN_TMP, {"Username": "solo-leave"})
        self._expect(client, 200)

        client.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(client, RESP_OK_GLOBAL)

        client.send(1, MAIN_MENU_CREATE_GAME, {"Mode": GAME_MODE_VS})
        self._expect(client, 202)

        client.send(REQ_TYPE_GLOBAL, GLOBAL_LEAVE, {})
        self._expect(client, RESP_OK_GLOBAL)

        client.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(client, RESP_OK_GLOBAL)

    def test_two_clients_play_one_hangman_game(self):
        """Test two clients creating, joining, and completing a Hangman game."""

        # Connect both clients to the test server.
        creator = self._connect_client()

        joiner = self._connect_client()

        # Log in both clients with unique usernames.
        creator.send(CLIENT_STATE_LOGIN, USER_LOGIN_TMP, {"Username": "host"})
        self._expect(creator, 200)
        creator.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(creator, RESP_OK_GLOBAL)

        joiner.send(CLIENT_STATE_LOGIN, USER_LOGIN_TMP, {"Username": "guesser"})
        self._expect(joiner, 200)
        joiner.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(joiner, RESP_OK_GLOBAL)

        # Have the first client create a new game.
        creator.send(1, MAIN_MENU_CREATE_GAME, {"Mode": GAME_MODE_VS})
        game_code = self._expect(creator, 202)["LobbyCode"]

        # Have the second client join using the lobby code returned by the server.
        joiner.send(1, MAIN_MENU_JOIN_GAME, {"Code": game_code})
        self._expect(joiner, 202)
        self._expect(creator, CAST_PLAYER_JOIN)
        joiner.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(joiner, RESP_OK_GLOBAL)
        creator.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(creator, RESP_OK_GLOBAL)

        # Start the game from the host client.
        creator.send(2, LOBBY_START_GAME, {})

        # Receive the role assigned to each client.
        self._expect(creator, RES_OK_FORCE_START_GAME)
        creator_role = self._expect(creator, 301)["Role"]["Code"]
        joiner_role = self._expect(joiner, 301)["Role"]["Code"]

        # Verify that one client is the host and the other is the guesser.
        self.assertEqual(
            {creator_role, joiner_role},
            {GAME_ROLE_HOST, GAME_ROLE_GUESSER}
        )
        creator.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(creator, RESP_OK_GLOBAL)
        joiner.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(joiner, RESP_OK_GLOBAL)

        # Assign the host and guesser variables based on their server-assigned roles.
        host, guesser = (
            (creator, joiner)
            if creator_role == GAME_ROLE_HOST
            else (joiner, creator)
        )
        guesser_name = "host" if guesser is creator else "guesser"

        # The host selects the word that the guesser must discover.
        word = "cat"
        host.send(CLIENT_STATE_GAME, GAME_SET_WORD, {"Word": word})
        self._expect(host, 204)

        # Verify that both clients receive the initial word length.
        self.assertEqual(self._expect(creator, 304)["WordLength"], len(word))
        self.assertEqual(self._expect(joiner, 304)["WordLength"], len(word))

        # Have the guesser submit each letter in the correct word.
        for letter in word:
            guesser.send(CLIENT_STATE_GAME, GAME_SET_GUESS, {"Guess": letter})

            # Verify that the server accepts the guess.
            self._expect(guesser, 204)

            # Receive the game updates broadcast to both clients.
            creator_update = self._expect(creator, 306)
            joiner_update = self._expect(joiner, 306)

            # Verify that both clients receive the same updated word state.
            self.assertEqual(creator_update["Word"], joiner_update["Word"])

        # Verify that the game has ended after all letters were guessed.
        self.assertTrue(creator_update["GameOver"])

        # Verify that the completed word matches the original word.
        self.assertEqual(creator_update["Word"], word)

        # Receive the final game results from both clients.
        creator_result = self._expect(creator, 305)
        joiner_result = self._expect(joiner, 305)

        # Verify that both clients receive the correct result indicating the guesser won.
        self.assertEqual(creator_result, joiner_result)
        guesser_result = next(
            player
            for player in creator_result["Players"]
            if player["Name"] == guesser_name
        )
        self.assertTrue(guesser_result["IsWinner"])

    def test_disconnect_all_command_closes_active_connections(self):
        clients = [
            socket.create_connection((HOST, self.port), timeout=MESSAGE_TIMEOUT)
            for _ in range(2)
        ]
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as control_socket:
                control_socket.settimeout(MESSAGE_TIMEOUT)
                control_socket.sendto(
                    json.dumps({
                        "command": "disconnect_all",
                        "token": SERVER_CONTROL_TOKEN,
                    }).encode("utf-8"),
                    ("127.0.0.1", self.port),
                )
                response_bytes, _ = control_socket.recvfrom(4096)

            response = json.loads(response_bytes.decode("utf-8"))
            self.assertEqual(response["token"], SERVER_CONTROL_TOKEN)
            self.assertGreaterEqual(response["disconnected"], len(clients))
            for client_socket in clients:
                client_socket.settimeout(MESSAGE_TIMEOUT)
                self.assertEqual(client_socket.recv(1), b"")
        finally:
            for client_socket in clients:
                client_socket.close()

    def test_two_clients_take_turns_in_dual_game(self):
        """Test two clients alternating guesses in a DUAL Hangman game."""

        creator = self._connect_client()
        joiner = self._connect_client()

        creator.send(CLIENT_STATE_LOGIN, USER_LOGIN_TMP, {"Username": "host"})
        self._expect(creator, 200)
        creator.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(creator, RESP_OK_GLOBAL)
        joiner.send(CLIENT_STATE_LOGIN, USER_LOGIN_TMP, {"Username": "guesser"})
        self._expect(joiner, 200)
        joiner.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(joiner, RESP_OK_GLOBAL)

        creator.send(
            1, MAIN_MENU_CREATE_GAME, {"Mode": GAME_MODE_DUAL}
        )
        game_code = self._expect(creator, 202)["LobbyCode"]
        joiner.send(1, MAIN_MENU_JOIN_GAME, {"Code": game_code})
        self._expect(joiner, 202)
        self._expect(creator, CAST_PLAYER_JOIN)
        joiner.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(joiner, RESP_OK_GLOBAL)
        creator.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(creator, RESP_OK_GLOBAL)

        creator.send(2, LOBBY_START_GAME, {})
        self._expect(creator, RES_OK_FORCE_START_GAME)
        self.assertEqual(
            self._expect(creator, 301)["Role"]["Code"], GAME_ROLE_GUESSER
        )
        self.assertEqual(
            self._expect(joiner, 301)["Role"]["Code"], GAME_ROLE_GUESSER
        )
        creator.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(creator, RESP_OK_GLOBAL)
        joiner.send(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        self._expect(joiner, RESP_OK_GLOBAL)

        clients = {"host": creator, "guesser": joiner}
        lives = {"host": 5, "guesser": 5}
        previous_player = None

        for letter in "abcdefghijklmnopqrstuvwxyz":
            creator.send(CLIENT_STATE_GAME, GAME_INFO, {})
            game_info = self._expect(creator, 204)
            active_name = game_info["ActivePlayer"]
            self.assertIn(active_name, clients)

            if previous_player is not None:
                other_name = "guesser" if previous_player == "host" else "host"
                expected_active = (
                    other_name if lives[other_name] > 0
                    else previous_player if lives[previous_player] > 0
                    else None
                )
                self.assertEqual(active_name, expected_active)

            active_client = clients[active_name]
            other_client = clients[
                "guesser" if active_name == "host" else "host"
            ]
            active_client.send(
                CLIENT_STATE_GAME, GAME_SET_GUESS, {"Guess": letter}
            )
            result = self._expect(active_client, 204)
            other_update = self._expect(other_client, 306)
            self.assertEqual(other_update["Guesser"], active_name)
            lives[active_name] = result["Life"]

            if result["GameOver"]:
                creator_result = self._expect(creator, 305)
                joiner_result = self._expect(joiner, 305)
                self.assertIn("Word", creator_result)
                self.assertEqual(creator_result, joiner_result)
                break

            previous_player = active_name
        else:
            self.fail("DUAL game did not finish after all letters were guessed")


# Run the test suite when this file is executed directly.
if __name__ == "__main__":
    unittest.main()
