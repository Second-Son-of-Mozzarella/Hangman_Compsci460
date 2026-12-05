import json
import queue
import random
import re
import socket
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from Server.Const.Server import (
    REQ_TYPE_GLOBAL,
    RESP_OK_GENERIC,
    RESP_OK_GLOBAL,
    RESP_OK_MAIN_MENU,
)
from Server.Const.Shared import (
    CLIENT_STATE_LOGIN,
    CLIENT_STATE_MAIN_MENU,
    GLOBAL_CLIENT_INFO,
    GAME_MODE_MSG,
    GAME_MODE_SOLO,
    MAIN_MENU_JOIN_GAME,
    MAIN_MENU_VIEW_GAMES,
    USER_LOGIN_TMP,
)
from Server.GUI.taskbar import set_app_user_model_id


HOST = "localhost"
PORT = 5000
RESPONSE_TIMEOUT = 10
COMMANDS_DOC = Path(__file__).resolve().with_name("Commands.csv")
STATE_ROW_PATTERN = re.compile(r'^(?P<code>\d+),"(?P<name>[^"]+)"$')
COMMAND_ROW_PATTERN = re.compile(
    r'^(?P<state_code>\d+),(?P<action_code>\d+),"(?P<name>[^"]+)",'
    r'"(?P<required_body>.*)","(?P<optional_body>.*)"$'
)
BODY_FIELD_PATTERN = re.compile(
    r'"(?P<name>[^"]+)"\s*:\s*(?P<type>[A-Za-z]+)'
    r'(?:\((?P<options>[^)]*)\)|\[(?P<bracket_options>[^\]]*)\])?'
)
FIELD_DEFAULT_PATTERN = re.compile(r"\|DEFAULT=(?P<value>[^,}]+)")


def parse_required_fields(body_spec):
    matches = list(BODY_FIELD_PATTERN.finditer(body_spec))
    fields = []
    for index, match in enumerate(matches):
        segment_end = (
            matches[index + 1].start()
            if index + 1 < len(matches)
            else len(body_spec)
        )
        field = {
            "name": match.group("name"),
            "type": match.group("type").upper(),
        }
        options = match.group("options") or match.group("bracket_options")
        if options is not None:
            field["options"] = [
                option.strip() for option in options.split(",")
            ]
        default_match = FIELD_DEFAULT_PATTERN.search(
            body_spec[match.end():segment_end]
        )
        if default_match is not None:
            default_value = default_match.group("value").strip()
            if default_value != "-":
                field["default"] = default_value
        fields.append(field)
    return fields


def load_command_metadata(path=COMMANDS_DOC):
    metadata = {"states": {}, "actions": {}}
    reading_actions = False
    with path.open(encoding="utf-8") as request_file:
        for line_number, raw_line in enumerate(request_file, start=1):
            line = raw_line.strip()
            if not line:
                continue
            if line.startswith("#"):
                if line.startswith("## ") and not line.startswith("### "):
                    reading_actions = False
                continue
            if line == "state_code,action_code,action_name,required_body,optional_body":
                reading_actions = True
                continue

            state_match = STATE_ROW_PATTERN.fullmatch(line)
            if state_match is not None:
                state_code = int(state_match.group("code"))
                if state_code in metadata["states"]:
                    raise ValueError(
                        f"Duplicate state entry in {path.name} on line {line_number}."
                    )
                metadata["states"][state_code] = state_match.group("name")
                continue

            if not reading_actions:
                continue

            command_match = COMMAND_ROW_PATTERN.fullmatch(line)
            if command_match is None:
                raise ValueError(
                    f"Invalid command entry in {path.name} on line {line_number}."
                )

            state_code = int(command_match.group("state_code"))
            action_code = int(command_match.group("action_code"))
            if state_code not in metadata["states"]:
                raise ValueError(
                    f"Unknown state in {path.name} on line {line_number}."
                )
            key = (state_code, action_code)
            if key in metadata["actions"]:
                raise ValueError(
                    f"Duplicate command entry in {path.name} on line {line_number}."
                )
            metadata["actions"][key] = {
                "name": command_match.group("name"),
                "required_fields": parse_required_fields(
                    command_match.group("required_body")
                ),
            }
    return metadata


def get_field_choices(field):
    options = field.get("options")
    if not options or "ANY" in options:
        return None
    if field["name"] == "Mode":
        return [
            (GAME_MODE_MSG[int(option)], option)
            for option in options
        ]
    if field["name"] == "Visibility":
        return [("Public", "1"), ("Private", "0")]
    return [(option, option) for option in options]


def get_field_options(field):
    choices = get_field_choices(field)
    if choices is None:
        return None
    return [label for label, _ in choices]


def build_request_body(command_metadata, values):
    body = {}
    for field in command_metadata["required_fields"]:
        value = values[field["name"]]
        choices = get_field_choices(field)
        if choices is not None:
            value_by_label = dict(choices)
            option_values = list(value_by_label.values())
            if value in value_by_label:
                value = value_by_label[value]
            elif value not in option_values:
                try:
                    int(value)
                except ValueError:
                    pass
                else:
                    raise ValueError(
                        f"{field['name']} must be one of "
                        + ", ".join(value_by_label)
                        + "."
                    )
        if field["type"] == "INT":
            try:
                value = int(value)
            except ValueError as error:
                raise ValueError(
                    f"{field['name']} must be an integer."
                ) from error
        body[field["name"]] = value
    if body.get("Mode") == GAME_MODE_SOLO:
        body["Visibility"] = 0
        body["MaxPlayers"] = 1
    return body


def extract_game_codes(response):
    body = response.get("Body")
    games = body.get("Games") if isinstance(body, dict) else None
    if not isinstance(games, list):
        raise ValueError("Server response did not contain a game list.")

    game_codes = []
    seen_codes = set()
    for index, game in enumerate(games):
        if not isinstance(game, dict):
            raise ValueError(f"Game entry {index + 1} is malformed.")
        code = game.get("Code")
        if not isinstance(code, str):
            raise ValueError(f"Game entry {index + 1} has no valid code.")
        if code not in seen_codes:
            seen_codes.add(code)
            game_codes.append(code)
    return game_codes


def is_global_action(action, command_metadata):
    return (
        (4, action["Code"]) in command_metadata["actions"]
        or action.get("Name") == "Global"
    )


def get_command_metadata(action, command_metadata):
    return command_metadata["actions"].get(
        (action["Type"], action["Code"]),
        command_metadata["actions"].get(
            (4, action["Code"]),
            {
                "name": action.get("Message") or "Unknown command",
                "required_fields": [],
            },
        ),
    )


def encode_request(request_type, action, body):
    body_bytes = json.dumps(body).encode("utf-8")
    header = (
        f"Size:{len(body_bytes)}\t"
        f"CommandType:{request_type}\t"
        f"Action:{action}\n"
    )
    return header.encode("utf-8") + body_bytes


def read_exact(reader, size):
    data = bytearray()
    while len(data) < size:
        chunk = reader.read(size - len(data))
        if not chunk:
            raise ConnectionError("Server closed the connection.")
        data.extend(chunk)
    return bytes(data)


def receive_message(reader):
    header = reader.readline()
    if not header:
        raise ConnectionError("Server closed the connection.")

    match = re.fullmatch(
        rb"Size:(\d+)\tCode:(\d+)", header.rstrip(b"\r\n")
    )
    if match is None:
        raise ValueError("Received an invalid response header.")

    body_size = int(match.group(1))
    body_bytes = read_exact(reader, body_size)
    body = json.loads(body_bytes.decode("utf-8")) if body_size else {}
    return {"Code": int(match.group(2)), "Body": body}


class ClientWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("Project One - Client")
        self.root.geometry("850x650")
        self.root.minsize(650, 450)
        self.events = queue.Queue()
        self.connection = None
        self.reader = None
        self.responses = None
        self.reader_stop = None
        self.display_next_response = threading.Event()
        self.busy = False
        self.actions_refresh_pending = False
        self.available_game_codes = []
        self.closed = False
        self.command_buttons = []
        self.metadata_error = None
        try:
            self.command_metadata = load_command_metadata()
        except (OSError, ValueError) as error:
            self.command_metadata = {"states": {}, "actions": {}}
            self.metadata_error = str(error)

        connection_frame = ttk.Frame(root, padding=8)
        connection_frame.pack(fill=tk.X)
        ttk.Label(connection_frame, text="Username").pack(side=tk.LEFT, padx=(0, 6))
        self.username = tk.StringVar(
            value=f"user-{random.randint(0, 1000)}-{random.randint(0, 1000)}"
        )
        self.username_entry = ttk.Entry(
            connection_frame, textvariable=self.username, width=24
        )
        self.username_entry.pack(side=tk.LEFT, padx=(0, 8))
        self.connect_button = ttk.Button(
            connection_frame, text="Connect", command=self.connect
        )
        self.connect_button.pack(side=tk.LEFT)
        self.status = ttk.Label(connection_frame, text="Not connected")
        self.status.pack(side=tk.LEFT, padx=10)

        self.actions_frame = ttk.Frame(root, padding=(8, 0, 8, 8))
        self.actions_frame.pack(fill=tk.X)
        self.actions_frame.columnconfigure(0, weight=1)
        self.actions_frame.columnconfigure(1, weight=1)
        self.global_actions_frame = ttk.LabelFrame(
            self.actions_frame, text="GLOBAL", padding=8
        )
        self.global_actions_frame.grid(
            row=0, column=0, sticky=tk.NSEW, padx=(0, 4)
        )
        self.state_actions_frame = ttk.LabelFrame(
            self.actions_frame, text="State commands", padding=8
        )
        self.state_actions_frame.grid(
            row=0, column=1, sticky=tk.NSEW, padx=(4, 0)
        )

        output_controls = ttk.Frame(root, padding=(8, 0, 8, 2))
        output_controls.pack(fill=tk.X)
        ttk.Button(
            output_controls,
            text="Clear Output",
            command=self.clear_output,
        ).pack(side=tk.RIGHT)

        output_frame = ttk.Frame(root, padding=(8, 0, 8, 8))
        output_frame.pack(fill=tk.BOTH, expand=True)
        self.output = ttk.Treeview(
            output_frame,
            columns=("value",),
            show="tree headings",
        )
        self.output.heading("#0", text="Key")
        self.output.heading("value", text="Value")
        self.output.column("#0", width=240, stretch=True)
        self.output.column("value", width=560, stretch=True)
        output_scrollbar = ttk.Scrollbar(
            output_frame, orient=tk.VERTICAL, command=self.output.yview
        )
        self.output.configure(yscrollcommand=output_scrollbar.set)
        self.output.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        output_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self.drain_events)
        if self.metadata_error is None:
            self.root.after(100, self.connect)
        else:
            self.connect_button.configure(state=tk.DISABLED)
            self.status.configure(text="Command metadata unavailable")
            self.append_output("Could not load Commands.csv: " + self.metadata_error)

    def connect(self):
        if self.busy or self.connection is not None:
            return
        username = self.username.get().strip()
        if not username:
            self.status.configure(text="Enter a username first.")
            return

        self.busy = True
        self.available_game_codes = []
        self.connect_button.configure(state=tk.DISABLED)
        self.username_entry.configure(state=tk.DISABLED)
        self.status.configure(text="Connecting...")
        threading.Thread(
            target=self.connect_worker, args=(username,), daemon=True
        ).start()

    def connect_worker(self, username):
        connection = None
        reader = None
        responses = queue.Queue()
        reader_stop = threading.Event()
        connection_ready = threading.Event()
        try:
            connection = socket.create_connection(
                (HOST, PORT), timeout=RESPONSE_TIMEOUT
            )
            connection.settimeout(None)
            reader = connection.makefile("rb")
            threading.Thread(
                target=self.receive_worker,
                args=(
                    connection,
                    reader,
                    responses,
                    reader_stop,
                    connection_ready,
                ),
                daemon=True,
            ).start()

            connection.sendall(
                encode_request(
                    CLIENT_STATE_LOGIN,
                    USER_LOGIN_TMP,
                    {"Username": username},
                )
            )
            login_response = self.receive_response(responses)
            if login_response["Code"] != RESP_OK_GENERIC:
                reader_stop.set()
                self.events.put(
                    ("connect_failed", self.response_text(login_response))
                )
                return

            response = self.query_actions(connection, responses)
            actions = self.extract_actions(response)
            if self.closed:
                return
            self.events.put(
                (
                    "connected",
                    connection,
                    reader,
                    username,
                    actions,
                    responses,
                    reader_stop,
                )
            )
            connection_ready.set()
            connection = None
            reader = None
        except (OSError, ValueError) as error:
            reader_stop.set()
            if not self.closed:
                self.events.put(("connect_failed", str(error)))
        finally:
            if connection is not None or reader is not None:
                reader_stop.set()
            if reader is not None:
                reader.close()
            if connection is not None:
                connection.close()

    def receive_worker(
        self, connection, reader, responses, reader_stop, connection_ready
    ):
        try:
            while not self.closed and not reader_stop.is_set():
                response = receive_message(reader)
                if 300 <= response["Code"] < 400:
                    self.events.put(("broadcast", response))
                else:
                    if self.display_next_response.is_set():
                        self.events.put(("action_response", response))
                        self.display_next_response.clear()
                    responses.put(response)
        except (OSError, ValueError) as error:
            self.display_next_response.clear()
            responses.put(error)
            if (
                not self.closed
                and connection_ready.wait(RESPONSE_TIMEOUT)
                and not reader_stop.is_set()
            ):
                self.events.put(("disconnected", connection, str(error)))

    @staticmethod
    def receive_response(responses):
        try:
            response = responses.get(timeout=RESPONSE_TIMEOUT)
        except queue.Empty as error:
            raise TimeoutError("Timed out waiting for a server response.") from error
        if isinstance(response, Exception):
            raise response
        return response

    def query_actions(self, connection, responses):
        connection.sendall(
            encode_request(REQ_TYPE_GLOBAL, GLOBAL_CLIENT_INFO, {})
        )
        response = self.receive_response(responses)
        if response["Code"] != RESP_OK_GLOBAL:
            raise ValueError(
                "Server rejected the command query: "
                + self.response_text(response)
            )
        return response

    @staticmethod
    def extract_actions(response):
        body = response.get("Body")
        actions = body.get("Actions") if isinstance(body, dict) else None
        if not isinstance(actions, list):
            raise ValueError("Server response did not contain an action list.")

        unique_actions = []
        seen = set()
        for action in actions:
            if not isinstance(action, dict):
                raise ValueError("Server returned a malformed command.")
            request_type = action.get("Type")
            code = action.get("Code")
            if not isinstance(request_type, int) or not isinstance(code, int):
                raise ValueError("Server returned a command without integer codes.")
            key = (request_type, code)
            if key not in seen:
                seen.add(key)
                unique_actions.append(action)
        return unique_actions

    @staticmethod
    def response_text(response):
        body = response.get("Body")
        if isinstance(body, dict):
            return str(body.get("Message", json.dumps(body, ensure_ascii=False)))
        return json.dumps(body, ensure_ascii=False)

    def send_action(self, action, command_metadata, field_inputs):
        if self.busy or self.connection is None:
            return
        try:
            body = build_request_body(
                command_metadata,
                {
                    name: input_field.get()
                    for name, input_field in field_inputs.items()
                },
            )
        except ValueError as error:
            self.status.configure(text=str(error))
            return

        self.busy = True
        self.set_command_buttons(tk.DISABLED)
        self.status.configure(text="Sending command...")
        threading.Thread(
            target=self.action_worker,
            args=(
                self.connection,
                self.responses,
                self.reader_stop,
                action,
                body,
            ),
            daemon=True,
        ).start()

    def action_worker(self, connection, responses, reader_stop, action, body):
        try:
            self.display_next_response.set()
            connection.sendall(
                encode_request(action["Type"], action["Code"], body)
            )
            response = self.receive_response(responses)
            self.display_next_response.clear()
            updated_actions = self.extract_actions(
                self.query_actions(connection, responses)
            )
            if not self.closed:
                self.events.put(
                    ("action_complete", response, updated_actions, action)
                )
        except (OSError, ValueError) as error:
            self.display_next_response.clear()
            if not self.closed and not reader_stop.is_set():
                self.events.put(("disconnected", connection, str(error)))

    def show_actions(self, actions):
        for panel in (self.global_actions_frame, self.state_actions_frame):
            for widget in panel.winfo_children():
                widget.destroy()
        self.command_buttons = []

        global_actions = [
            action
            for action in actions
            if is_global_action(action, self.command_metadata)
        ]
        state_actions = [
            action
            for action in actions
            if not is_global_action(action, self.command_metadata)
        ]
        state_codes = {action["Type"] for action in state_actions}
        if len(state_codes) == 1:
            state_code = next(iter(state_codes))
            state_title = self.command_metadata["states"].get(
                state_code, "State commands"
            )
        elif state_codes:
            state_title = "State commands"
        else:
            state_title = "No state commands"
        self.state_actions_frame.configure(text=state_title)

        self.render_action_panel(self.global_actions_frame, global_actions)
        self.render_action_panel(self.state_actions_frame, state_actions)

    def render_action_panel(self, panel, actions):
        if not actions:
            ttk.Label(panel, text="No commands available.").pack(anchor=tk.W)
            return

        for action in actions:
            command_metadata = get_command_metadata(
                action, self.command_metadata
            )
            action_frame = ttk.Frame(panel)
            action_frame.pack(fill=tk.X, pady=3)
            field_inputs = {}
            button = ttk.Button(
                action_frame,
                text=command_metadata["name"],
                command=lambda selected=action, metadata=command_metadata, inputs=field_inputs: self.send_action(
                    selected, metadata, inputs
                ),
            )
            button.pack(fill=tk.X)
            self.command_buttons.append(button)

            for field in command_metadata["required_fields"]:
                field_frame = ttk.Frame(action_frame)
                field_frame.pack(fill=tk.X, pady=(3, 0))
                ttk.Label(field_frame, text=field["name"]).pack(
                    side=tk.LEFT, padx=(0, 6)
                )
                options = get_field_options(field)
                is_game_code = (
                    action["Type"] == CLIENT_STATE_MAIN_MENU
                    and action["Code"] == MAIN_MENU_JOIN_GAME
                    and field["name"] == "Code"
                )
                if is_game_code:
                    field_input = ttk.Combobox(
                        field_frame,
                        values=self.available_game_codes,
                        state="normal",
                    )
                elif options is not None:
                    field_input = ttk.Combobox(
                        field_frame, values=options, state="readonly"
                    )
                    choices = get_field_choices(field)
                    default = field.get("default")
                    default_option = next(
                        (
                            label for label, value in choices
                            if value == default
                        ),
                        options[0],
                    )
                    field_input.set(default_option)
                else:
                    field_input = ttk.Entry(field_frame)
                    if "default" in field:
                        field_input.insert(0, field["default"])
                field_input.pack(side=tk.LEFT, fill=tk.X, expand=True)
                field_inputs[field["name"]] = field_input


    def set_command_buttons(self, state):
        for button in self.command_buttons:
            button.configure(state=state)

    def append_output(self, text):
        item = self.output.insert("", tk.END, text=text, values=("",))
        self.output.see(item)

    @staticmethod
    def display_response_value(value):
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "true" if value else "false"
        return str(value)

    def insert_response_value(self, parent, key, value):
        if isinstance(value, dict):
            summary = f"{{{len(value)} fields}}" if value else "{}"
            item = self.output.insert(
                parent, tk.END, text=str(key), values=(summary,), open=False
            )
            for child_key, child_value in value.items():
                self.insert_response_value(item, child_key, child_value)
        elif isinstance(value, list):
            summary = f"[{len(value)} items]" if value else "[]"
            item = self.output.insert(
                parent, tk.END, text=str(key), values=(summary,), open=False
            )
            for index, child_value in enumerate(value):
                self.insert_response_value(item, f"[{index}]", child_value)
        else:
            self.output.insert(
                parent,
                tk.END,
                text=str(key),
                values=(self.display_response_value(value),),
            )

    def append_response(self, label, response):
        for item in self.output.get_children(""):
            self.output.item(item, open=False)

        root = self.output.insert(
            "", tk.END, text=label, values=("",), open=True
        )
        self.output.insert(
            root,
            tk.END,
            text="Code",
            values=(self.display_response_value(response.get("Code")),),
        )
        body = response.get("Body", {})
        if isinstance(body, dict):
            for key, value in body.items():
                self.insert_response_value(root, key, value)
        elif body is not None:
            self.insert_response_value(root, "Body", body)
        self.output.see(root)

    def clear_output(self):
        items = self.output.get_children("")
        if items:
            self.output.delete(*items)

    def drain_events(self):
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break

            if event[0] == "connected":
                (
                    _,
                    self.connection,
                    self.reader,
                    username,
                    actions,
                    self.responses,
                    self.reader_stop,
                ) = event
                self.busy = False
                self.connect_button.configure(text="Connected")
                self.status.configure(text="Connected as " + username)
                self.append_output("Connected and loaded commands from server.")
                self.show_actions(actions)
                if self.actions_refresh_pending:
                    self.refresh_actions()
            elif event[0] == "action_response":
                self.append_response("Response", event[1])
            elif event[0] == "connect_failed":
                self.busy = False
                self.actions_refresh_pending = False
                self.username_entry.configure(state=tk.NORMAL)
                self.connect_button.configure(state=tk.NORMAL, text="Retry")
                self.status.configure(text="Connection failed")
                self.append_output("Connection failed: " + event[1])
                self.show_actions([])
            elif event[0] == "action_complete":
                _, response, actions, action = event
                self.busy = False
                self.status.configure(
                    text="Command completed"
                    if response["Code"] < 400
                    else "Server rejected the command"
                )
                if (
                    action["Type"] == CLIENT_STATE_MAIN_MENU
                    and action["Code"] == MAIN_MENU_VIEW_GAMES
                    and response["Code"] == RESP_OK_MAIN_MENU
                ):
                    try:
                        self.available_game_codes = extract_game_codes(response)
                    except ValueError as error:
                        self.status.configure(text="Invalid game list response")
                        self.append_output("Could not load game codes: " + str(error))
                self.show_actions(actions)
                if self.actions_refresh_pending:
                    self.refresh_actions()
            elif event[0] == "actions_refreshed":
                actions = event[1]
                self.busy = False
                self.status.configure(text="Menu refreshed")
                self.show_actions(actions)
                if self.actions_refresh_pending:
                    self.refresh_actions()
            elif event[0] == "disconnected":
                _, connection, error = event
                if connection is not self.connection:
                    continue
                self.close_connection()
                self.busy = False
                self.actions_refresh_pending = False
                self.username_entry.configure(state=tk.NORMAL)
                self.connect_button.configure(state=tk.NORMAL, text="Reconnect")
                self.status.configure(text="Disconnected")
                self.append_output("Connection lost: " + error)
                self.show_actions([])
            elif event[0] == "broadcast":
                response = event[1]
                self.append_response("Broadcast", response)
                self.refresh_actions()
        self.root.after(100, self.drain_events)

    def refresh_actions(self):
        if self.connection is None or self.responses is None:
            self.actions_refresh_pending = True
            return
        if self.busy:
            self.actions_refresh_pending = True
            return

        self.actions_refresh_pending = False
        self.busy = True
        self.set_command_buttons(tk.DISABLED)
        self.status.configure(text="Refreshing menu...")
        threading.Thread(
            target=self.actions_refresh_worker,
            args=(self.connection, self.responses, self.reader_stop),
            daemon=True,
        ).start()

    def actions_refresh_worker(self, connection, responses, reader_stop):
        try:
            actions = self.extract_actions(
                self.query_actions(connection, responses)
            )
            if not self.closed:
                self.events.put(("actions_refreshed", actions))
        except (OSError, ValueError) as error:
            if not self.closed and not reader_stop.is_set():
                self.events.put(("disconnected", connection, str(error)))

    def close_connection(self):
        if self.reader_stop is not None:
            self.reader_stop.set()
            self.reader_stop = None
        if self.connection is not None:
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        if self.reader is not None:
            self.reader.close()
            self.reader = None
        if self.connection is not None:
            self.connection.close()
            self.connection = None
        self.responses = None

    def close(self):
        self.closed = True
        self.close_connection()
        self.root.destroy()


if __name__ == "__main__":
    set_app_user_model_id("SecondSonMozzarella.Hangman.Client")
    root = tk.Tk()
    ClientWindow(root)
    root.mainloop()
