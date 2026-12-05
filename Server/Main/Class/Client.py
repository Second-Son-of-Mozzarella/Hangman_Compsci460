import threading, socket

from Server.Log.Logger import log
from Server.Const.Const import *

from uuid import uuid4

class Client:
    def __init__(self, clientSocket, addr, username="", state=CLIENT_STATE_LOGIN):
        self.socket = clientSocket
        self.username = username
        self.id = uuid4()
        self.addr = addr
        self.lock = threading.Lock()
        self.socket_lock = threading.Lock()
        self.socket.settimeout(None)  # 30-second timeout
        self.currentGame = None
        self.currentState = state
        self.responseQueue = []

    #-------------------------------------------
    # > GETTERS
    #-------------------------------------------
    def get_id(self):
        return self.id
    
    def get_socket(self):
        return self.socket

    def get_username(self):
        return self.username 

    def get_addr(self):
        with self.lock:
            return self.addr

    def get_curr_game_safe(self):
        with self.lock:
            return self.currentGame

    def get_curr_state(self):
        with self.lock:
            return self.currentState
        
    #-------------------------------------------
    # > SETTERS
    #-------------------------------------------
    def set_username(self, username):
        with self.lock:
            self.username = username

    def set_curr_game_safe(self, gameCode):
        with self.lock:
            self.currentGame = gameCode
            return True
        return False

    def set_curr_state(self, state):
        log(f"client changing state, new state: {state}", LOG_DEBUG)
        with self.lock:
            self.currentState = state
            return True
        return False
    
    #-------------------------------------------
    # > UTIL
    #-------------------------------------------
    def disconnect(self):
        try:
            self.socket.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        with self.socket_lock:
            self.socket.close()

    def send_response(self, response):
        log(f"CLIENT - SENDING RESPONSE: {response}", LOG_DEBUG)
        with self.socket_lock:
            self.socket.sendall(response.encode("utf-8"))

    def wait_for_request(self, timeout=None):
        log(f"CLIENT - REQUEST WAIT")

        try:
            self.socket.settimeout(timeout)
            request = self.socket.recv(1024)
            if not request:
                return None
            return request.decode('utf-8')

        except socket.timeout:
            log(f"client request timed out after {timeout} seconds",
                logSeverity=LOG_WARN)
            return None
