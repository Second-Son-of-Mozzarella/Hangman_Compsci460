import os
import socket
import subprocess
import sys
import time
import tkinter as tk
from tkinter import messagebox
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR))
os.chdir(PROJECT_DIR)

from Server.Const.Settings import HOST, PORT
from Server.GUI.gui_client import ClientWindow


def start_server():
    environment = os.environ.copy()
    environment["SERVER_HOST"] = HOST
    environment["SERVER_PORT"] = str(PORT)
    server = subprocess.Popen(
        [sys.executable, "-m", "Server.Main.Server"],
        cwd=PROJECT_DIR,
        env=environment,
    )

    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise RuntimeError(
                f"The server stopped during startup (exit code {server.returncode})."
            )
        try:
            with socket.create_connection((HOST, PORT), timeout=0.2):
                return server
        except OSError:
            time.sleep(0.1)

    stop_server(server)
    raise TimeoutError(f"The server did not start listening on {HOST}:{PORT}.")


def stop_server(server):
    if server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()


def main():
    server = None
    try:
        server = start_server()
        root = tk.Tk()
        ClientWindow(root)
        root.mainloop()
    finally:
        if server is not None:
            stop_server(server)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError, TimeoutError) as error:
        messagebox.showerror("Hangman", str(error))
