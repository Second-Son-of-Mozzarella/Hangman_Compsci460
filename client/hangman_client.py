import threading
import time

from Server.Const.ResponseCodes import (
    CAST_GAME_OVER,
    CAST_GAME_START,
    CAST_GUESSER_GUESS,
    CAST_LOBBY_DISBAND,
    CAST_WORD_SELECTED,
    RES_CAST_MSG,
)
from Server.Const.Server import GAME_ROLE_HOST

from client import display


# INPUT HELPERS

def ask_number(prompt: str, default: int, minimum: int):
    while True:
        answer = input(f"{prompt} [{default}]: ").strip()

        if answer == "":
            return default

        if answer.isdigit() and int(answer) >= minimum:
            return int(answer)

        print(f"Enter a number that is at least {minimum}.")


def ask_choice(prompt: str, default: str, choices: list):
    while True:
        answer = input(f"{prompt} [{default}]: ").strip().lower()

        if answer == "":
            return default

        if answer in choices:
            return answer

        print(f"Choose one of: {', '.join(choices)}")


class HangmanClient:

    def __init__(self, connection):
        self.conn = connection
        self.connected = True
        self.replies = []
        self.events = []

        self.username = None
        self.lobby_code = None
        self.is_creator = False
        self.mode = "vs"
        self.max_lives = 6
        self.min_length = None
        self.max_length = None
        self.players = []

        listener = threading.Thread(target=self.listen, daemon=True)
        listener.start()

    def run(self):
        try:
            self.enter_username()
            self.main_menu()

        except KeyboardInterrupt:
            print("\nLeaving the game...")

        except ConnectionError as error:
            print(f"\nLost connection to the server: {error}")

        self.conn.close()
        print("Goodbye!")


    # TALKING TO THE SERVER

    def listen(self):
        """
        Runs in the background and reads every message from the server.

        Other players' guesses get printed right away, other broadcasts get saved
        for the game, and everything else is a reply to our last request.
        """

        try:
            while True:
                message = self.conn.receive()

                if message.code == CAST_GUESSER_GUESS:
                    # Our own guesses already show up from the server's reply.
                    if message.get("Player") != self.username:
                        display.show_other_guess(message)

                elif message.code in RES_CAST_MSG:
                    self.events.append(message)

                else:
                    self.replies.append(message)

        except (OSError, ValueError):
            self.connected = False

    def send(self, command_type: str, action: str, body: dict = None):
        """Send a request and wait for the server's reply."""

        self.conn.send_request(command_type, action, body)

        while len(self.replies) == 0:
            if not self.connected:
                raise ConnectionError("server closed the connection")

            time.sleep(0.1)

        return self.replies.pop(0)

    def wait_for(self, codes: list):
        """
        Wait for one of these broadcasts and return it.

        Anything else that shows up first is skipped.
        """

        while True:
            while len(self.events) == 0:
                if not self.connected:
                    raise ConnectionError("server closed the connection")

                time.sleep(0.1)

            message = self.events.pop(0)

            if message.code in codes:
                return message


    # USERNAME

    def enter_username(self):
        while True:
            name = input("Enter a username: ").strip()

            if not name.replace("_", "").isalnum() or len(name) > 20:
                print("Usernames can only use letters, numbers and _ (max 20).")
                continue

            response = self.send("Init", "Username", {"Username": name})

            if response.ok:
                self.username = response.get("Username", name)
                print(f"Welcome, {self.username}!")
                return

            display.show_error(response)


    # MAIN MENU

    def main_menu(self):
        while True:
            self.events = []  # Forget anything left over from an old lobby.

            display.title("Main menu")
            print("1) New game")
            print("2) Join a game by lobby code")
            print("3) Find public games")
            print("4) Join a random public game")
            print("5) Quit")

            choice = input("> ").strip()

            if choice == "1":
                self.create_game()

            elif choice == "2":
                code = input("Lobby code: ").strip()

                if code.replace("-", "").isalnum():
                    self.join_lobby("JoinGame", {"LobbyCode": code})
                else:
                    print("Lobby codes look like 123-456.")

            elif choice == "3":
                self.find_games()

            elif choice == "4":
                self.join_lobby("RandomGame", None)

            elif choice == "5":
                return

            else:
                print("Choose 1-5.")

    def create_game(self):
        display.title("New game (press Enter for defaults)")
        print("Game modes:")
        print("  vs   - one player picks the word, everyone else guesses")
        print("  dual - the server picks the word, everyone guesses")
        print("  solo - the server picks the word, just you")

        mode = ask_choice("Game mode", "vs", ["vs", "dual", "solo"])

        if mode == "solo":
            visibility = 0
            players = 1
        else:
            visibility = 1 if ask_choice(
                "Public or private", "public", ["public", "private"]
            ) == "public" else 0
            players = ask_number("Max players", 2, 2)

        lives = ask_number("Starting lives", 6, 1)
        min_length = ask_number("Minimum word length", 3, 1)
        max_length = ask_number("Maximum word length", 15, min_length)

        response = self.send("MainMenu", "NewGame", {
            "Mode": mode,
            "Visibility": visibility,
            "MaxPlayers": players,
            "StartingLives": lives,
            "MinWordLength": min_length,
            "MaxWordLength": max_length,
        })

        if not response.ok:
            display.show_error(response)
            return

        self.lobby_code = response.get("LobbyCode", "?")
        self.is_creator = True
        self.mode = mode
        self.max_lives = lives
        self.min_length = min_length
        self.max_length = max_length

        if mode != "solo":
            print(f"Created lobby {self.lobby_code}. Share the code with your friends!")

        self.lobby([self.username])

    def join_lobby(self, action: str, body: dict):
        response = self.send("MainMenu", action, body)

        if not response.ok:
            display.show_error(response)
            return

        self.lobby_code = response.get("GameCode", "?")
        self.is_creator = False
        self.mode = response.get("Mode", "vs")
        self.max_lives = int(response.get("StartingLives", 6))
        self.min_length = None
        self.max_length = None

        print(f"Joined lobby {self.lobby_code}.")
        self.lobby(response.get("Players", []))

    def find_games(self):
        response = self.send("MainMenu", "FindGame")

        if not response.ok:
            display.show_error(response)
            return

        games = response.get("Games", [])
        codes = []
        for game in games:
            codes.append(game.get("Code"))

        if len(codes) == 0:
            print("No public games right now. Make one!")
            return

        display.title("Public games")

        for code in codes:
            print(f"  {code}")


    # LOBBY

    def lobby(self, players: list):
        self.players = list(players)
        display.title(f"Lobby {self.lobby_code} ({self.mode} mode)")
        print(f"Players: {', '.join(players)}")

        while True:
            if self.is_creator:
                start = self.host_lobby()
            else:
                start = self.wait_in_lobby()

            if start is None:
                return

            self.play_game(start)
            display.title(f"Back in lobby {self.lobby_code}")

    def host_lobby(self):
        """Lobby menu for the host. Returns None if we leave."""

        while True:
            print("\n1) View players  2) Start game  3) Leave lobby")
            choice = input("> ").strip()

            if choice == "1":
                self.view_players()

            elif choice == "2":
                response = self.send("Lobby", "StartGame")

                if response.ok:
                    return self.wait_for([CAST_GAME_START])

                display.show_error(response)

            elif choice == "3":
                self.leave_lobby()
                return None

            else:
                print("Choose 1-3.")

    def wait_in_lobby(self):
        """Wait for the host to start the game. Returns None if we leave."""

        print("Waiting for the host to start the game (Ctrl+C to leave)...")

        try:
            message = self.wait_for([CAST_GAME_START, CAST_LOBBY_DISBAND])

        except KeyboardInterrupt:
            print()
            self.leave_lobby()
            return None

        if message.code == CAST_LOBBY_DISBAND:
            print("The host closed the lobby.")
            return None

        return message

    def view_players(self):
        response = self.send("Lobby", "ViewPlayers")

        if response.ok:
            print(f"Players: {', '.join(response.get('Players', []))}")
        else:
            display.show_error(response)

    def leave_lobby(self):
        response = self.send("Lobby", "LeaveLobby")

        if response.ok:
            print("Left the lobby.")
        else:
            display.show_error(response)


    # GAME

    def play_game(self, start):
        self.mode = start.get("Mode", self.mode).lower()
        self.max_lives = int(start.get("Lives", self.max_lives))

        role = start.get("Role", {})
        if isinstance(role, dict) and role.get("Code") == GAME_ROLE_HOST:
            self.choose_word()
            stats = None
        else:
            stats = self.guess_word()

        if stats is None:
            stats = self.wait_for([CAST_GAME_OVER])
        self.show_final_stats(stats)

    def choose_word(self):
        """Pick the word for the guessers (vs mode)."""

        display.title("You pick the word")

        while True:
            word = input("Word for the guessers: ").strip().lower()

            if not word.isalpha():
                print("Letters only.")
                continue

            if self.min_length and (len(word) < self.min_length or len(word) > self.max_length):
                print(f"The word has to be {self.min_length}-{self.max_length} letters.")
                continue

            response = self.send("GameAction", "WordToGuess", {"Word": word})

            if response.ok:
                break

            display.show_error(response)

        print(f"'{word}' it is! Waiting for the guessers, their guesses will show up here.")

    def guess_word(self):
        display.title("You are guessing")
        if self.mode == "vs":
            print("Waiting for the word...")
            start = self.wait_for([CAST_WORD_SELECTED])
            word = start.get("Word", {})
            length = int(start.get("Length", word.get("Size", 0)))
            hint = word.get("Hint")
            board = (
                ["_" if letter == "*" else letter for letter in hint]
                if isinstance(hint, str)
                else ["_"] * length
            )
        else:
            print("The server selected the word. Guess a letter to reveal it.")
            board = []

        guessed = []
        lives = self.max_lives

        if board:
            print(f"The word has {len(board)} letters. Go!")
            display.show_status(board, guessed, lives, self.max_lives)

        while (not board or "_" in board) and lives > 0:
            letter = input("Guess a letter: ").strip().lower()

            if len(letter) != 1 or not letter.isalpha():
                print("Enter one letter.")
                continue

            if letter in guessed:
                print(f"You already guessed '{letter}'.")
                continue

            response = self.send("GameAction", "SubmitGuess", {"Letter": letter})

            if not response.ok:
                display.show_error(response)
                continue

            hint = response.get("Word")
            if isinstance(hint, str):
                board = ["_" if char == "*" else char for char in hint]
            lives = int(response.get("Life", lives))
            guessed = response.get("Guesses", guessed)
            if response.get("LetterValid"):
                print(f"\nYes! '{letter}' is in the word.")
            else:
                print(f"\nNo '{letter}' in the word.")

            display.show_status(board, guessed, lives, self.max_lives)
            if response.get("GameOver"):
                if response.get("WordGuessed"):
                    print("You got it!")
                elif lives <= 0:
                    print("Out of lives!")
                return response.body

        if board and "_" not in board:
            print("You got it!")
        else:
            print("Out of lives!")

        if self.mode != "solo":
            print("Waiting for everyone else to finish...")
        return None

    def show_final_stats(self, stats):
        display.title("Game over")
        print(f"The word was: {stats.get('Word', '?')}")

        players = stats.get("Players", [])
        results = stats.get("Results", [])

        for i, player in enumerate(players):
            if isinstance(player, dict):
                result = "Winner" if player.get("Winner") else "Finished"
                print(
                    f"  {player.get('Name', '?')}: {result} "
                    f"({player.get('GuessCount', 0)} guesses)"
                )
            else:
                result = results[i] if i < len(results) else "Finished"
                print(f"  {player}: {result}")

        if stats.get("Winner"):
            print(f"Winner: {stats.get('Winner')}")
        elif stats.get("Won"):
            print(f"Winner: {self.username}")