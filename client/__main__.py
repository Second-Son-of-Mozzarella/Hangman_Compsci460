from client.connection import Connection
from client.hangman_client import HangmanClient


HOST = "127.0.0.1"
PORT = 5000


if __name__ == "__main__":
    try:
        connection = Connection(HOST, PORT)
    except OSError:
        print(f"Could not connect to {HOST}:{PORT}. Is the server running?")
        raise SystemExit(1)

    print(f"Connected to {HOST}:{PORT}")
    HangmanClient(connection).run()
