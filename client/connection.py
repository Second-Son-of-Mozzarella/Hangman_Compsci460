import socket

SUCCESS_CODES = [200, 201, 202, 203, 204]

CODE_MEANINGS = {
    200: "Generic success",
    201: "Init command success",
    202: "Main-menu command success",
    203: "Lobby command success",
    204: "Game action command success",
    400: "Generic error",
    401: "Invalid command header",
    402: "Invalid command action",
    403: "Invalid username",
    404: "Invalid player count to start game",
    405: "Invalid game role",
    406: "Invalid or repeated guess",
}


class Response:
    """A message from the server: a code and a body."""

    def __init__(self, code: int, body: dict):
        self.code = code
        self.body = body
        self.ok = code in SUCCESS_CODES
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
    Build a request to send to the server.

    Format: Size:N<tab>CommandType:X<tab>CommandAction:Y<newline>{body}
    """

    if body is None:
        body = {}

    payload = f"CommandType:{command_type}\tCommandAction:{action}\n{make_body(body)}"
    size = len(payload.encode())

    return f"Size:{size}\t{payload}".encode()


def read_response(payload: str):
    """Turn "Code:200<newline>Body:{...}" into a Response."""

    code_line, body_line = payload.split("\n", 1)
    code = int(code_line.replace("Code:", ""))
    body = read_body(body_line.replace("Body:", "", 1))

    return Response(code, body)


# CONNECTION

class Connection:

    def __init__(self, host: str, port: int):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.connect((host, port))

    def send_request(self, command_type: str, action: str, body: dict = None):
        self.sock.sendall(make_request(command_type, action, body))

    def receive(self):
        """Wait for the next message from the server."""

        # Read "Size:N" one byte at a time up to the tab.
        size_text = ""

        while True:
            byte = self.sock.recv(1)

            if not byte:
                raise ConnectionError("server closed the connection")

            if byte == b"\t":
                break

            size_text += byte.decode()

        size = int(size_text.replace("Size:", ""))

        # Then read the rest of the message.
        data = b""

        while len(data) < size:
            chunk = self.sock.recv(size - len(data))

            if not chunk:
                raise ConnectionError("server closed the connection")

            data += chunk

        return read_response(data.decode())

    def close(self):
        self.sock.close()
