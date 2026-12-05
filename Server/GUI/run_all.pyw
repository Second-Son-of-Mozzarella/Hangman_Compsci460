import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText


ROOT = Path(__file__).resolve().parent.parent.parent
SERVER_MODULE = "Server.Main.Server"
CLIENT_MODULE = "Server.GUI.gui_client"
sys.path.insert(0, str(ROOT))

from Server.GUI.taskbar import set_app_user_model_id


def filter_output_text(text, query):
    if not query:
        return text
    query = query.casefold()
    return "".join(
        line
        for line in text.splitlines(keepends=True)
        if query in line.casefold()
    )


def python_executable():
    executable = Path(sys.executable)
    if executable.name.lower() == "pythonw.exe":
        console_executable = executable.with_name("python.exe")
        if console_executable.exists():
            return str(console_executable)
    return sys.executable


def gui_python_executable():
    executable = Path(sys.executable)
    if executable.name.lower() == "python.exe":
        gui_executable = executable.with_name("pythonw.exe")
        if gui_executable.exists():
            return str(gui_executable)
    return sys.executable


class ServerWindow:
    def __init__(self, root):
        self.root = root
        self.root.title("Hangman - Server")
        self.root.geometry("850x500")
        self.events = queue.Queue()
        self.process = None
        self.restart_pending = False
        self.closing = False
        self.output_content = ""

        filter_controls = ttk.Frame(root, padding=(8, 8, 8, 0))
        filter_controls.pack(fill=tk.X)
        ttk.Label(filter_controls, text="Filter logs").pack(
            side=tk.LEFT, padx=(0, 6)
        )
        self.filter_text = tk.StringVar()
        self.filter_text.trace_add("write", self.refresh_output)
        self.filter_entry = ttk.Entry(
            filter_controls, textvariable=self.filter_text
        )
        self.filter_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        ttk.Button(
            filter_controls,
            text="Clear Filter",
            command=lambda: self.filter_text.set(""),
        ).pack(side=tk.LEFT, padx=(6, 0))

        self.output = ScrolledText(root, state=tk.DISABLED, wrap=tk.WORD)
        self.output.pack(fill=tk.BOTH, expand=True, padx=8, pady=(8, 8))

        controls = ttk.Frame(root)
        controls.pack(fill=tk.X, padx=8, pady=(0, 8))
        self.start_button = ttk.Button(
            controls, text="Start Server", command=self.start_server
        )
        self.start_button.pack(side=tk.LEFT, padx=4)
        self.clear_log_button = ttk.Button(
            controls,
            text="Clear Log",
            command=self.clear_log,
        )
        self.clear_log_button.pack(side=tk.LEFT, padx=4)
        self.restart_button = ttk.Button(
            controls,
            text="Restart Server",
            command=self.restart_server,
            state=tk.DISABLED,
        )
        self.restart_button.pack(side=tk.LEFT, padx=4)
        self.stop_button = ttk.Button(
            controls,
            text="Stop Server",
            command=self.stop_server,
            state=tk.DISABLED,
        )
        self.stop_button.pack(side=tk.LEFT, padx=4)
        self.client_button = ttk.Button(
            controls,
            text="Start Client GUI",
            command=self.start_client,
            state=tk.DISABLED,
        )
        self.client_button.pack(side=tk.LEFT, padx=4)
        self.status = ttk.Label(controls, text="Starting server...")
        self.status.pack(side=tk.LEFT, padx=8)

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self.drain_events)
        self.root.after(0, self.start_server)

    def start_server(self):
        if self.process is not None or self.closing:
            return

        self.append_output("$ python -u -m " + SERVER_MODULE + "\n")
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            process = subprocess.Popen(
                [python_executable(), "-u", "-m", SERVER_MODULE],
                cwd=str(ROOT),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=creation_flags,
                env=os.environ.copy(),
            )
        except OSError as error:
            self.append_output("Could not start server: " + str(error) + "\n")
            self.status.configure(text="Server failed to start")
            return

        self.process = process
        self.status.configure(text="Server starting...")
        self.update_controls()
        threading.Thread(
            target=self.read_output, args=(process,), daemon=True
        ).start()

    def read_output(self, process):
        if process.stdout is not None:
            for line in process.stdout:
                self.events.put(("output", line))
        self.events.put(("exit", process, process.wait()))

    def drain_events(self):
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break

            if event[0] == "output":
                self.append_output(event[1])
                continue

            _, process, return_code = event
            if process is not self.process:
                continue
            self.process = None
            self.append_output(
                "\nServer exited with code " + str(return_code) + "\n"
            )
            if self.closing:
                self.root.destroy()
                return
            if self.restart_pending:
                self.restart_pending = False
                self.start_server()
            else:
                self.status.configure(text="Server stopped")
                self.update_controls()

        self.root.after(100, self.drain_events)

    def append_output(self, text):
        self.output_content += text
        if self.filter_text.get():
            self.refresh_output()
            return

        self.output.configure(state=tk.NORMAL)
        self.output.insert(tk.END, text)
        self.output.see(tk.END)
        self.output.configure(state=tk.DISABLED)

    def refresh_output(self, *_args):
        text = filter_output_text(
            self.output_content, self.filter_text.get()
        )
        self.output.configure(state=tk.NORMAL)
        self.output.delete("1.0", tk.END)
        self.output.insert(tk.END, text)
        self.output.see(tk.END)
        self.output.configure(state=tk.DISABLED)

    def clear_log(self):
        self.output_content = ""
        self.output.configure(state=tk.NORMAL)
        self.output.delete("1.0", tk.END)
        self.output.configure(state=tk.DISABLED)

    def restart_server(self):
        if self.process is None:
            self.start_server()
            return
        if self.process.poll() is None:
            self.restart_pending = True
            self.status.configure(text="Restarting server...")
            self.process.terminate()

    def stop_server(self):
        self.restart_pending = False
        if self.process is not None and self.process.poll() is None:
            self.status.configure(text="Stopping server...")
            self.process.terminate()

    def start_client(self):
        if self.process is None or self.process.poll() is not None:
            return

        executable = gui_python_executable()
        creation_flags = 0
        if Path(executable).name.lower() != "pythonw.exe":
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            subprocess.Popen(
                [executable, "-m", CLIENT_MODULE],
                cwd=str(ROOT),
                creationflags=creation_flags,
            )
        except OSError as error:
            self.append_output("Could not start client: " + str(error) + "\n")
            return
        self.append_output("Opened client GUI.\n")

    def update_controls(self):
        running = self.process is not None and self.process.poll() is None
        self.start_button.configure(
            state=tk.DISABLED if self.process is not None else tk.NORMAL
        )
        self.restart_button.configure(
            state=tk.NORMAL if running else tk.DISABLED
        )
        self.stop_button.configure(state=tk.NORMAL if running else tk.DISABLED)
        self.client_button.configure(
            state=tk.NORMAL if running else tk.DISABLED
        )

    def close(self):
        self.closing = True
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            self.status.configure(text="Stopping server...")
        else:
            self.root.destroy()


if __name__ == "__main__":
    set_app_user_model_id("SecondSonMozzarella.Hangman.Server")
    root = tk.Tk()
    ServerWindow(root)
    root.mainloop()
