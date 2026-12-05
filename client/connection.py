import json
import socket

from Server.Const.Server import (
    REQ_TYPE_GAME,
    REQ_TYPE_GLOBAL,
    REQ_TYPE_LOGIN,
    REQ_TYPE_LOBBY,
    REQ_TYPE_MAIN_MENU,
    REQ_ACT_VIEW_PLAYERS,
)
from Server.Const.Shared import (
    GAME_MODE_DUAL,
    GAME_MODE_SOLO,
    GAME_MODE_VS,
    GAME_SET_GUESS,
    GAME_SET_WORD,
    GLOBAL_LEAVE,
    LOBBY_START_GAME,
    MAIN_MENU_CREATE_GAME,
    MAIN_MENU_JOIN_GAME,
    MAIN_MENU_RANDOM_GAME,
    MAIN_MENU_VIEW_GAMES,
    USER_LOGIN_TMP,
)

from Server.Const.ResponseCodes import (
    MAX_RESP_OK,
    MIN_RESP_OK,
    CAST_GAME_OVER,
    CAST_GAME_START,
    CAST_GUESSER_GUESS,
    CAST_LOBBY_DISBAND,
    CAST_WORD_SELECTED,
    RES_ERR_GENERIC,
    RES_ERR_GUESS_INVALID,
    RES_ERR_HEADER_ACTION,
    RES_ERR_HEADER_TYPE,
    RES_ERR_START_PLAYER_COUNT,
    RES_ERR_USERNAME_CREATE,
    RESP_OK_GAME_ACTION,
    RESP_OK_GENERIC,
    RESP_OK_INIT,
    RESP_OK_LOBBY,
    RESP_OK_MAIN_MENU,
    RES_OK_FORCE_START_GAME,
)

CODE_MEANINGS = {
    RESP_OK_GENERIC: "Generic success",
    RESP_OK_INIT: "Init command success",
    RESP_OK_MAIN_MENU: "Main-menu command success",
    RESP_OK_LOBBY: "Lobby command success",
    RESP_OK_GAME_ACTION: "Game action command success",
    RES_OK_FORCE_START_GAME: "Game started",
    RES_ERR_GENERIC: "Generic error",
    RES_ERR_HEADER_TYPE: "Invalid command header",
    RES_ERR_HEADER_ACTION: "Invalid command action",
    RES_ERR_USERNAME_CREATE: "Invalid username",
    RES_ERR_START_PLAYER_COUNT: "Invalid player count to start game",
    RES_ERR_GUESS_INVALID: "Invalid or repeated guess",
}


class Response:
    """A message from the server: a code and a body."""

    def __init__(self, code: int, body: dict):
        self.code = code
        self.body = body
        self.ok = MIN_RESP_OK <= code <= MAX_RESP_OK
        self.meaning = CODE_MEANINGS.get(code, "Unknown code")

    def get(self, key: str, default=None):
        return self.body.get(key, default)


# BODY FORMAT
# {Key:value,Key2:[a,b,c]}

def make_body(data: dict):
    """Turn a dictionary into a message body."""

    parts = []

    for key, value in data.items():
        if isinstance(value, list):
            value = "[" + ",".join([str(item) for item in value]) + "]"

        parts.append(f"{key}:{value}")

    return "{" + ",".join(parts) + "}"


def read_body(text: str):
    """Turn a message body back into a dictionary."""

    text = text.strip()[1:-1]  # Remove the { }.

    # Split on commas, but not the ones inside [ ].
    parts = []
    current = ""
    in_list = False

    for char in text:
        if char == "[":
            in_list = True
        elif char == "]":
            in_list = False

        if char == "," and not in_list:
            parts.append(current)
            current = ""
        else:
            current += char

    if current != "":
        parts.append(current)

    data = {}

    for part in parts:
        key, value = part.split(":", 1)
        value = value.strip()

        if value.startswith("["):
            value = value[1:-1]

            if value == "":
                value = []
            else:
                value = value.split(",")

        data[key.strip()] = value

    return data


# MESSAGES

def make_request(command_type: str, action: str, body: dict = None):
    """
    Build a request using the server's numeric header and JSON body.
    """
    request_codes = {
        ("Init", "Username"): (REQ_TYPE_LOGIN, USER_LOGIN_TMP),
        ("MainMenu", "NewGame"): (REQ_TYPE_MAIN_MENU, MAIN_MENU_CREATE_GAME),
        ("MainMenu", "JoinGame"): (REQ_TYPE_MAIN_MENU, MAIN_MENU_JOIN_GAME),
        ("MainMenu", "FindGame"): (REQ_TYPE_MAIN_MENU, MAIN_MENU_VIEW_GAMES),
        ("MainMenu", "RandomGame"): (REQ_TYPE_MAIN_MENU, MAIN_MENU_RANDOM_GAME),
        ("Lobby", "StartGame"): (REQ_TYPE_LOBBY, LOBBY_START_GAME),
        ("Lobby", "ViewPlayers"): (REQ_TYPE_LOBBY, REQ_ACT_VIEW_PLAYERS),
        ("Lobby", "LeaveLobby"): (REQ_TYPE_GLOBAL, GLOBAL_LEAVE),
        ("GameAction", "WordToGuess"): (REQ_TYPE_GAME, GAME_SET_WORD),
        ("GameAction", "SubmitGuess"): (REQ_TYPE_GAME, GAME_SET_GUESS),
    }

    try:
        request_type, request_action = request_codes[(command_type, action)]
    except KeyError as error:
        raise ValueError(f"Unsupported client request: {command_type}/{action}") from error

    body = dict(body or {})
    if (command_type, action) == ("MainMenu", "NewGame"):
        mode = body.get("Mode", "vs")
        body["Mode"] = {
            "vs": GAME_MODE_VS,
            "dual": GAME_MODE_DUAL,
            "solo": GAME_MODE_SOLO,
        }.get(mode, mode)
    elif (command_type, action) == ("MainMenu", "JoinGame"):
        body = {"Code": body.get("LobbyCode", body.get("Code", ""))}
    elif (command_type, action) == ("GameAction", "SubmitGuess"):
        body = {"Guess": body.get("Letter", body.get("Guess", ""))}

    body_text = json.dumps(body)
    request = (
        f"Size:{len(body_text)}\tType:{request_type}\t"
        f"Action:{request_action}\n{body_text}"
    )
    return request.encode("utf-8")


def read_response(payload: str):
    """Decode a code line followed by the server's JSON body."""

    code_line, body_line = payload.split("\n", 1)
    code = int(code_line.replace("Code:", ""))
    body = json.loads(body_line)

    return Response(code, body)


# CONNECTION

class Connection:

    def __init__(self, host: str, port: int):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((host, port))

    def send_request(self, command_type: str, action: str, body: dict = None):
        self.sock.sendall(make_request(command_type, action, body))

    def receive(self):
        """Read a server response header and its length-prefixed JSON body."""
        header = bytearray()
        while not header.endswith(b"\n"):
            chunk = self.sock.recv(1)
            if not chunk:
                raise ConnectionError("server closed the connection")
            header.extend(chunk)

        try:
            size_field, code_field = header.decode("utf-8").rstrip("\r\n").split("\t")
            size = int(size_field.removeprefix("Size:"))
            code = int(code_field.removeprefix("Code:"))
        except (ValueError, UnicodeDecodeError) as error:
            raise ValueError("Received an invalid server response header.") from error

        body = bytearray()
        while len(body) < size:
            chunk = self.sock.recv(size - len(body))
            if not chunk:
                raise ConnectionError("server closed the connection")
            body.extend(chunk)

        return read_response(f"Code:{code}\n{body.decode('utf-8')}")

    def close(self):
        self.sock.close()
