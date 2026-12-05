import threading

from Server.Const.Server import *

from Server.Main.Class.Local import ActivePlayers

from Server.Main.Class.Player import Player

from random import shuffle

MIN_WORD_LEN = 3
MAX_WORD_LEN = 12

MIN_PLAYER = 2
MAX_PLAYER = 6

GUESSER_LIFE = 5

DO_TURN_ORDER = False

GAME_VISIBLE = GAME_VISIBILITY_PUBLIC

class GameSettings:

    @staticmethod
    def game_settings_factory(
        mode, isVisible=GAME_VISIBLE, guesserLife=GUESSER_LIFE, minWordLen=MIN_WORD_LEN,
        maxWordLen=MAX_WORD_LEN, minPlayer=MIN_PLAYER, maxPlayer=MAX_PLAYER, doTurnOrder=DO_TURN_ORDER
    ):
        minPlayer = 1 if mode == GAME_MODE_SOLO else minPlayer
        maxPlayer = 1 if mode == GAME_MODE_SOLO else maxPlayer

        return GameSettings(
            minWordLen, maxWordLen, minPlayer, maxPlayer, 
            guesserLife, doTurnOrder, isVisible
        )

    def __init__(self,
        minWordLength, maxWordLength, minPlayerCount, maxPlayerCount, guesserLife, doTurnOrder, isVisible
    ):
        self.playerCount = {"Min": minPlayerCount, "Max": maxPlayerCount}
        self.wordLength  = {"Min": minWordLength,  "Max": maxWordLength}

        self.guesserLife = guesserLife

        self.doTurnOrder = doTurnOrder

        self.isVisible = isVisible
    #-------------------------------------------
    # > GETTERS
    #-------------------------------------------
    def get_player_count(self):
        return self.playerCount
    def get_word_length(self):
        return self.wordLength
    def get_guesser_life(self):
        return self.guesserLife
    def get_do_turn_order(self):
        return self.doTurnOrder
    def get_is_visible(self):
        return self.isVisible
    
    #-------------------------------------------
    # > SETTERS
    #-------------------------------------------
    def set_player_count(self, count):
        self.playerCount = count
    def set_word_length(self, leng):
        self.wordLength = leng
    def set_guesser_life(self, life):
        self.guesserLife = life
    def set_do_turn_order(self, doOrder):
        self.doTurnOrder = doOrder
    def set_is_visible(self, visible):
        self.isVisible = visible

class Game:
    @staticmethod
    def game_factory(client, gameCode, mode, settings=None):
        settings = GameSettings.game_settings_factory(mode) if settings is None else settings
        return Game(gameCode, mode, settings, Player.player_factory(client), GAME_STATE_PRE)
        
    def __init__(self, gameCode, gameMode, settings, host, gameState):
        self.lock = threading.Lock()

        self.activePlayers = ActivePlayers._ActivePlayerList()

        self.settings   = settings
        self.gameCode   = gameCode
        self.gameMode   = gameMode
        self.gameState  = gameState

        self.host     = host
        self.players  = [self.host]
        
        self.secretWord = ""

        self.disbanded  = False
        self.gameOver   = False

    #-------------------------------------------
    # > GETTERS
    #-------------------------------------------

    # > THREAD SAFE
    def get_players_safe(self):
        with self.lock:
            return self.players

    def get_code_safe(self):
        with self.lock:
            return self.gameCode

    def get_settings_safe(self):
        with self.lock:
            return self.settings

    def get_secret_word_safe(self):
        with self.lock:
            return self.secretWord

    def get_game_state_safe(self):
        with self.lock:
            return self.gameState

    def get_game_mode_safe(self):
        with self.lock:
            return self.gameMode

    def get_is_disbanded_safe(self):
        with self.lock:
            return self.disbanded

    def get_host_safe(self):
        with self.lock:
            return self.host

    def get_game_over_safe(self):
        with self.lock:
            return self.gameOver

    # > NOT THREAD SAFE
    def get_lock(self): # lock never changes, no need for thread lock
        return self.lock 

    def get_players(self):
        return self.players

    def get_disbanded(self):
        return self.disbanded

    def get_settings(self):
        return self.settings

    #-------------------------------------------
    # > SETTERS
    #-------------------------------------------

    # > THREAD SAFE
    def set_secret_word_safe(self, word):
        with self.lock:
            self.secretWord = word

    def set_game_state_safe(self, state):
        with self.lock:
            self.gameState = state

    def set_players_safe(self, players):
        with self.lock:
            self.players = players

    def set_is_disbanded_safe(self, disband):
        with self.lock:
            self.disbanded = disband

    def set_game_over_safe(self, over):
        with self.lock:
            self.self.gameOver = over

    def set_host_safe(self, host):
        with self.lock:
            self.host = host

    #-------------------------------------------
    # > UTIL
    #-------------------------------------------

    # > THREAD SAFE
    def remove_player_safe(self, player):
        with self.lock:
            return self.players.remove(player)

    def add_player_safe(self, player):
        with self.lock:
            self.players.append(player)

    # > NOT THREAD SAFE
    def add_player(self, player):
        self.players.append(player)

    def remove_player(self, player):
        return self.players.pop(player)