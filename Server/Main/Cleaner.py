import Server.Util.Helper.GameHelper as GameHelper
import Server.Util.Helper.PlayerHelper as PlayerHelper
import Server.Util.Helper.ClientHelper as ClientHelper

from Server.Log.Logger  import log
from Server.Const.Log    import *
from Server.Shared       import Games, Clients
from Server.DatabaseServerice import Services

from time import sleep
from copy import copy

INIT_WAIT = 5
LOOP_WAIT = 5

LOG_PATH = "./Out/cleaner.log"

def _print(msg, head=True, newLine=True):
    if head:
        msg = f"  > {msg}"
    # print(msg)
    out = open(LOG_PATH, "a")
    out.write(f"{'\n' if newLine else ''}{msg}")

def _check_games():
    _print("checkings games")
    g_copy = None
    with Games.games_lock:
        g_copy = copy(Games.games)

    if g_copy is None or len(g_copy) == 0:
        _print("games do not exist")
        return 

    removeGames = []
    _print(f"current games:\t{g_copy}")
    for game in g_copy.values():
        removeGame = False
        g_code = GameHelper.code(game)
        players = copy(GameHelper.players(game))
        if len(players) > 0:
            r_players = []
            for player in players:
                p_client = PlayerHelper.client(player)
                if Clients.client_exists(p_client):
                    cg_code = ClientHelper.game_code(p_client)
                    _print(f"comparing client game code ({cg_code}) to current game code ({g_code})")
                    if cg_code == g_code:
                        _print(f"codes match, player ({PlayerHelper.name(player)}) is active in current game")
                    else:
                        _print(f"codes do not match, player ({PlayerHelper.name(player)}) has left the game")
                        r_players.append(player)
                else:
                    _print(f"player ({PlayerHelper.name(player)}) no longer exists as client")
                    r_players.append(player)

            k = len(r_players)
            while len(r_players) > 0:
                n = (len(r_players) - k) + 1
                _print(f"removing player ({PlayerHelper.name(player)}) from game [{n}/{k}]")
                player = r_players.pop()
                GameHelper.remove_player(game, player)
        else:
            _print(f"no players in game ({g_code})")
            removeGame = True

        p_count = len(GameHelper.players(game))
        removeGame = p_count == 0
        _print(f"new player count:\t{p_count}, removing game:\t{removeGame}")
        if removeGame:
            removeGames.append(game)
        else:
            _print(f"keeping game:\t{g_code}")

    k = len(removeGames)
    while len(removeGames) > 0:
        j = len(r_players)
        n = (j-k)+1
        _print(f"removing game ({g_code}) from games [{n}/{k}]")
        game = removeGames.pop()
        Services.Lobby.end(game)
        Games.remove_game_safe(game)

from time import time

def _micro(n):
    return round(n* 1_000_000, 5)
def _s(n):
    return int(n)
def _ms(n):
    return round(n*1000, 5)
def _e(n):
    return round(n, 5)

def init():
    open(LOG_PATH, "w")
    _print(f"cleaner init called, waiting {INIT_WAIT} seconds to start", False, False)
    sleep(INIT_WAIT)
    _print("cleaner starting...\n", False)
    while True:
        _print("starting cleanup check...")
        s = time()
        _check_games()
        e = time()
        t = e - s
        _print(f"game check finished, total time:\t{_s(t)}s\t{_ms(t)}ms\t{_micro(t)}micro\t{_e(t)}\nwaiting for {LOOP_WAIT} seconds\n")
        sleep(LOOP_WAIT)