from client.connection import Connection
from client.hangman_client import HangmanClient

HOST = "127.0.0.1"  # Change this to the server's IP to play from another computer.
PORT = 5050

if __name__ == "__main__":
    try:
        connection = Connection(HOST, PORT)

    except OSError:
        print(f"Could not connect to {HOST}:{PORT}. Is the server running?")
        exit()

    print(f"Connected to {HOST}:{PORT}")
    HangmanClient(connection).run()