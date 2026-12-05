import threading
import Server.Util.Helper.GameHelper as GameHelper

from Server.Main.Class.Game import Game
from Server.Const.Server import *

games, games_lock = {}, threading.Lock()

def copy_games_safe():
    with games_lock:
        return games.copy()

def update_game(o_game, n_game):
    with games_lock:
        if o_game in games:
            o_code = GameHelper.code(o_game)
            n_code = GameHelper.code(n_game)
            if o_code == n_code:
                games[o_code] = n_game
                return True
    return False

    
def add_game(game):
    with games_lock:
        games[GameHelper.code(game)] = game

def remove_game_safe(game):
    with games_lock:
        return games.pop(GameHelper.code(game), None)

def get_game_safe(code):
    with games_lock:
        return games.get(code)
    
def get_all_game_codes_safe():
    codes = []
    with games_lock:
        for game in games.values():
            codes.append(GameHelper.code(game))
    return codes

def get_open_games_codes_safe():
    openGames = []
    with games_lock:
        g_copy = games.copy()
    for game in g_copy.values():
        if GameHelper.can_join(game):
            openGames.append(GameHelper.code(game))

    return openGames
