import threading
class Player:
    @staticmethod
    def player_factory(client):
        if client is None:
            return None
        else:
            return Player(client)
        
    def __init__(self, client):
        self.role = None
        self.client = client

        self.win = 0
        self.loss = 0

        self.won = False

        self.lock = threading.Lock()
        self.ready = False

        self.defaultLife = 5
        self.life = 5
        self.guesses = []

        self.secretWordHint = ""

    #-------------------------------------------
    # > GETTERS
    #-------------------------------------------
    def get_default_life_safe(self):
        with self.lock:
            return self.defaultLife
        
    def get_won_safe(self):
        with self.lock:
            return self.won
        
    def get_guesses_safe(self):
        with self.lock:
            return self.guesses
        
    def get_life_safe(self):
        with self.lock:
            return self.life
        
    def get_client_safe(self):
        with self.lock:
            return self.client
        
    def get_name_safe(self):
        with self.lock:
            return self.client.get_username()

    def get_role_safe(self):
        with self.lock:
            return self.role

    def get_ready_safe(self):
        with self.lock:
            return self.ready
        
    #-------------------------------------------
    # > SETTERS
    #-------------------------------------------
    def set_won_safe(self, won):
        with self.lock:
            self.won = won

    def set_guesses_safe(self, guesses):
        with self.lock:
            self.guesses = guesses

    def set_role_safe(self, role):
        with self.lock:
            self.role = role

    def set_ready_safe(self, isReady):
        with self.lock:
            self.ready = isReady
            return self.ready

    def set_default_life_safe(self, life):
        with self.lock:
            self.defaultLife = life
            return self.defaultLife
        
    def set_life_safe(self, life):
        with self.lock:
            self.life = life
            return self.life
        
    #-------------------------------------------
    # > UTIL
    #-------------------------------------------
    def reset_round_safe(self, life):
        with self.lock:
            self.life = life
            self.guesses = []
            self.won = False

    def add_guess_safe(self, guess):
        with self.lock:
            self.guesses.append(guess)
        
    def decrease_life_safe(self):
        with self.lock:
            self.life -= 1
            return self.life