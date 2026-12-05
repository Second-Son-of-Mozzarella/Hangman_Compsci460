from Server.Log.Logger import log

import Server.Util.Helper.GameHelper    as GameHelper
import Server.Util.Helper.ClientHelper  as ClientHelper

from Server.Const.Log import (
    LOG_WARN
)
from Server.Const.Messages import (
    GAME_ROLE_MSG
)

def add_guess(player, guess):
    player.add_guess_safe(guess)
    return player

def get_client(player):
    return player.get_client_safe()

def set_ready(player, ready):
    player.set_ready_safe(ready)
    return player

def set_role(player, role):
    player.set_role_safe(role)
    return player

def set_guesses(player, guesses):
    player.set_guesses_safe(guesses)
    return player

def set_life(player, life):
    player.set_life_safe(life)
    return player

def set_default_life(player, life):
    player.set_default_life_safe(life)
    return player



# PLAYER ACTIONS
def player_exists(client, game):
    """check if client is in list of player"""
    log(f"checking if player exists in game...")

    c_id = client.get_id()
    players = GameHelper.players(game)
    log(f"client id: {c_id}")

    if len(players) <= 0:
        log(f"could not find players in game", LOG_WARN)
        return False
    
    for player in players:
        p_id = player.get_client_safe().get_id()
        log(f"checking player id ({p_id}) against client id ({c_id})")
        if p_id == c_id:
            log(f"found player in game")
            return True

    log(f"player does not exist in game", LOG_WARN)
    return False

def get_name(player):
    return get_player_name(player)


def is_winner(player):
    return player.get_won_safe()

def set_winner(player, won):
    player.set_won_safe(won)
    return player

def role(player):
    code = player.get_role_safe()
    name = GAME_ROLE_MSG.get(code, "")
    return {"Code":code, "Name":name}

def client(player):
    return player.get_client_safe()

def life(player):
    return player.get_life_safe()

def name(player):
    return get_player_name(player)

def ready(player):
    return player.get_ready_safe()

def get_player_name(player):
    return player.get_name_safe()

def get_guess_list(player):
    return player.get_guesses_safe()

def guess_list(player):
    return get_guess_list(player)
def default_life(player):
    return player.get_default_life_safe()

def reset(player):
    log(f"resetting player ({name(player)}) ({ClientHelper.id(client(player))})")
    set_role(player, None)
    set_winner(player, False)
    set_ready(player, False)
    set_life(player, default_life(player))
    set_guesses(player, [])
    return player

def decrease_life(player):
    return player.decrease_life_safe()