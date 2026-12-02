import threading
import time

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
                broadcast = message.get("Broadcast")

                if broadcast == "GameGuess":
                    # Our own guesses already show up from the server's reply.
                    if message.get("Player") != self.username:
                        display.show_other_guess(message)

                elif broadcast:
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

    def wait_for(self, names: list):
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

            if message.get("Broadcast") in names:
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
            visibility = "private"
            players = 1
        else:
            visibility = ask_choice("Public or private", "public", ["public", "private"])
            players = ask_number("Max players", 2, 2)

        lives = ask_number("Starting lives", 6, 1)
        min_length = ask_number("Minimum word length", 3, 1)
        max_length = ask_number("Maximum word length", 15, min_length)

        response = self.send("MainMenu", "NewGame", {
            "Mode": mode,
            "Visibility": visibility,
            "PlayerCount": players,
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

        self.lobby_code = response.get("LobbyCode", "?")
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

        codes = response.get("LobbyCodes", [])

        if len(codes) == 0:
            print("No public games right now. Make one!")
            return

        display.title("Public games")

        for code in codes:
            print(f"  {code}")


    # LOBBY

    def lobby(self, players: list):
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
                    return self.wait_for(["GameStart"])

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
            message = self.wait_for(["GameStart", "LobbyClosed"])

        except KeyboardInterrupt:
            print()
            self.leave_lobby()
            return None

        if message.get("Broadcast") == "LobbyClosed":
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
        self.mode = start.get("Mode", self.mode)
        self.max_lives = int(start.get("Lives", self.max_lives))

        if start.get("Role") == "Host":
            self.choose_word()
        else:
            self.guess_word()

        stats = self.wait_for(["GameFinalStats"])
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
        print("Waiting for the word...")

        start = self.wait_for(["GuesserStart"])

        board = ["_"] * int(start.get("Length", 0))
        guessed = []
        lives = self.max_lives

        print(f"The word has {len(board)} letters. Go!")
        display.show_status(board, guessed, lives, self.max_lives)

        while "_" in board and lives > 0:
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

            guessed.append(letter)
            positions = response.get("Positions", [])

            if len(positions) > 0:
                for position in positions:
                    board[int(position)] = letter

                print(f"\nYes! '{letter}' is in the word.")
            else:
                lives -= 1
                print(f"\nNo '{letter}' in the word.")

            display.show_status(board, guessed, lives, self.max_lives)

        if "_" not in board:
            print("You got it!")
        else:
            print("Out of lives!")

        if self.mode != "solo":
            print("Waiting for everyone else to finish...")

    def show_final_stats(self, stats):
        display.title("Game over")
        print(f"The word was: {stats.get('Word', '?')}")

        players = stats.get("Players", [])
        results = stats.get("Results", [])

        for i in range(len(players)):
            print(f"  {players[i]}: {results[i]}")

        if stats.get("Winner"):
            print(f"Winner: {stats.get('Winner')}")