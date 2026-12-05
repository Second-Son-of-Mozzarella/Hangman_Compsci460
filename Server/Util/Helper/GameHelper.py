import random

from copy import copy
from Server.Const.Server import (
    GAME_STATE_INACTIVE, GAME_STATE_GUESSER, GAME_STATE_SELECTOR, 
    GAME_ROLE_GUESSER, GAME_ROLE_HOST
)
from Server.Const.Shared import CLIENT_STATE_LOBBY, CLIENT_STATE_GAME, GAME_MODE_MSG
from Server.Const.ResponseCodes import *
from Server.Main.Class.Player import Player

import Server.Shared.Games as Games
import Server.Util.Helper.PlayerHelper as PlayerHelper
import Server.Util.Helper.ClientHelper as ClientHelper

from Server.Log.Logger import log

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > PRIVATE HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _game_empty(game):
    return game.get_player_count_safe() <= 0

def _del_game(game):
    log(f"removing game ({game.get_code_safe()}) from games")
    Games.remove_game_safe(game)

def _generate_game_code(sections=2, sectionLen=4):
    """generate random game code"""
    code = ""
    validCodes = [48,49,50,51,52,53,54,55,56,57,97,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120,121,122]
    # print(validCodes)
    for i in range(0, sections):
        # print(f"i: {str(i)}")
        for j in range(0, sectionLen):
            charIndex = random.randint(0, len(validCodes)-1)
            code += chr(validCodes[charIndex])
        if i < sections - 1:
            code += '-'
    return code

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > UTIL FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def all_players_ready(game):
    _players = players(game)
    p_count = len(_players)
    r_count = 0
    for player in _players:
        if PlayerHelper.ready(player):
            r_count+=1
        else:
            break
    return (r_count == p_count)

def ready_player_count(game):
    r = 0
    nr = 0
    for p in players(game):
        if PlayerHelper.ready(p):
            r+=1
        else:
            nr+=1
    return tuple((r, nr))

def host_transfer(game):
    if len(players(game)) <= 1:
        return False
    o_host = host(game)
    _players = players(game).copy()
    _players.remove(o_host)
    n_host = random.choice(_players)
    if n_host == o_host:
        return False
    update_host(game, n_host)
    return True


def generate_secret_word():
    """get a random word for game of hangman"""
    words = ["test", "ran"]
    return random.choice(words)

def generate_unique_game_code():
    """attempt to generate a unique game code"""
    import Server.Shared.Games as Games
    maxAttempts = 10
    attempts = 0
    while True:
        code = _generate_game_code()
        codes = Games.get_all_game_codes_safe()
        if code not in codes:
            break
        attempts += 1
        if attempts >= maxAttempts:
            raise ValueError("Failed to generate unique game code")
    return code

def get_guess_pos(letter, word):
    """get position of letter in given word"""
    pos = []
    for i, char in enumerate(word):
        if char == letter:
            pos.append(i + 1)
    return pos

def letter_in_word(guess, word):
    """check if letter is in word"""
    return guess in word

def validate_guess(guess):
    """validate guess"""
    return len(guess) == 1 and guess.isalpha()

# def validate_word(word):
#     return True, ""

def player_broadcast(game, code=CAST_GENERIC, body=None, msg=None, c_ignore=None):
    """send a message to all clients in given game"""
    log(f"broadcasting message to all players in game: {game.get_code_safe()}")
    i_client = []
    if c_ignore is None:
        c_ignore = []
    for c in c_ignore:
        i_client.append(ClientHelper.id(c))
    if body is None:
        body = {}
    if msg is None:
        msg = RES_MSG.get(code, "")

    for p in players(game):
        p_client = p.get_client_safe()
        c_id = p_client.get_id()

        if c_id in i_client:
            log(f"ignoring client ({c_id})")
            continue

        log(f"broadcasting to client")
        ClientHelper.send(p_client, code, body, msg)

def get_secret_word_hint(word, guesses=None):
    """get hint string for secret word"""
    if guesses == None:
        return '*'*len(word)

    wordLen = len(word)
    unknownWord = '*' * wordLen
    wordList = list(unknownWord)

    # replace char's of guessed letters in word
    for g in guesses:
        if len(g["Pos"]) > 0:
            letter = g["Letter"]
            for pos in g["Pos"]:
                wordList[pos - 1] = letter

    # save new word hint
    return "".join(wordList)

def reset(game):
    """reset game and player info to default values"""
    log("game over... resetting game")
    # reset game info
    update_game_state(game, GAME_STATE_INACTIVE)
    set_secret_word(game, "")
    set_active_players(game, [])

    log("resetting players")

    # reset player info
    update_player_state_all(game, CLIENT_STATE_LOBBY)
    for player in players(game):
        PlayerHelper.reset(player)

    log("game cleanup complete")
    return game

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > SHARED GAMES FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def get_game(code):
    return Games.get_game_safe(code)

def get_random_game(maxAttempt=5):
    codes = Games.get_open_games_codes_safe()
    if not codes:
        return None
    randCode = random.choice(codes)
    randGame = Games.get_game_safe(randCode)
    return randGame

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME WRAPPER FUNCTIONS - UTIL
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# TODO : impliment player ready util function
# def players_ready(game):
#     return game.players_ready_safe()

def is_disbanded(game, disband=None):
    if disband is not None:
        game.set_is_disbanded_safe(disband)
    return game.get_is_disbanded_safe()

def is_game_over(game, over=None):
    if over is not None:
        game.set_game_over_safe(over)
    return game.get_game_over_safe()

def player_exists(game, player):
    return (player is not None) and (player in players(game))

def player_name_list(game):
    names = []
    for player in players(game):
        names.append(PlayerHelper.get_player_name(player))
    return names

def update_player_state_all(game, newState):
    for player in players(game):
        ClientHelper.update_client_state(PlayerHelper.get_client(player), newState)

def is_host(game, client):
    """check if client is host of given game"""
    c_id = client.get_id()
    g_host = host(game)
    if g_host:
        h_id = g_host.get_client_safe().get_id()
        return h_id == c_id
    return False

def try_add_player_from_client(game, client):
    game_lock = game.get_lock()
    with game_lock:
        settings = game.get_settings()
        maxPlayers = settings.get_player_count()["Max"]
        isVisible  = settings.get_is_visible()

        if game.get_disbanded():
            return False
        
        if (len(game.get_players()) >= maxPlayers) or (not isVisible):
            return False
        
        player = Player.player_factory(client)

        if player is None:
            return False
        
        game.add_player(player)
        return True

def remove_player_from_client(game, client):
    removed = None
    c_id = client.get_id()
    for p in game.get_player_list_safe():
        p_id = ClientHelper.id(PlayerHelper.get_client(p))
        if c_id == p_id:
            removed = remove_player(game, p)
            break
    if _game_empty(game):
        _del_game(game)
    return removed

def add_player(game, player):
    game.add_player_safe(player)

# def _remove_player_game():
#     pass
# def _remove_player_lobby():
#     pass
# def _cleanup():
#     pass

def remove_player(game, player):
    if player_exists(game, player):
        game.remove_player_safe(player)
        return True
    return False

def player_from_client(game, client):
    """return player obj from game using client if exists"""
    c_id = ClientHelper.id(client)
    for player in players(game):
        p_id = ClientHelper.id(PlayerHelper.get_client(player))
        if p_id == c_id:
            return player
    return None

def is_full(game):
    return len(players(game)) >= max_players(game)

def can_join(game):
    return (
        not is_full(game)
        and is_visible(game)
        and state(game) != GAME_STATE_GUESSER
    )

def randomize_players(game):
    g_players = players(game)
    random.shuffle(g_players)
    set_players(game, g_players)

def validate_word(game, word):
    if not isinstance(word, str):
        return False, "word must be a string"
    minLen = min_word_length(game)
    maxLen = max_word_length(game)
    actualLen = len(word)
    if not (word.isalpha()):
        return tuple((False, "word must contain only lettesr"))
    if actualLen >= maxLen:
        return tuple((False, f"word is too short, expected: {maxLen}, actual: {actualLen}"))
    if actualLen <= minLen:
        return tuple((False, f"word is too short, expected: {minLen}, actual: {actualLen}"))
    return tuple((True, ""))

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME WRAPPER FUNCTIONS - SETTERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def set_secret_word(game, word):
    # TODO : UPDATE DB
    game.set_secret_word_safe(word)

def update_game_state(game, newState):
    game.set_game_state_safe(newState)

def set_players(game, players):
    game.set_players_safe(players)

def update_host(game, host):
    game.set_host_safe(host)

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME WRAPPER FUNCTIONS - GETTERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def players(game):
    return game.get_players_safe()

def mode(game):
    code = game.get_game_mode_safe()
    msg = GAME_MODE_MSG.get(code, "Unknown")
    return {"Code": code, "Name": msg}

def secret_word(game):
    return game.get_secret_word_safe()

def state(game):
    return game.get_game_state_safe()

def code(game):
    return game.get_code_safe()

def host(game):
    return game.get_host_safe()

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME ACTIVE PLAYERS WRAPPER FUNCTIONS 
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def is_player_active(game, player):
    return game.activePlayers.contains(player)

def active_player_list(game):
    return game.activePlayers.to_list()

def remove_active_player(game, player):
    game.activePlayers.delete_node(player)
    log(f"removing active player: {player.get_client_safe().get_id()}")

def any_player_active(game):
    return not game.activePlayers.empty()

def shift_active_players(game):
    o_order = game.activePlayers.to_list()
    game.activePlayers.shift()
    n_order = game.activePlayers.to_list()
    log(f"shifting active players ({o_order}) -> ({n_order})")

def set_active_players(game, players=[]):
    game.activePlayers.from_list(players)

def randomize_active_players(game):
    game.activePlayers.randomize()

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME SETTINGS WRAPPER FUNCTIONS 
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def settings(game):
    return copy(game.get_settings_safe())

def max_players(game):
    return settings(game).get_player_count()["Max"]

def min_players(game):
    return settings(game).get_player_count()["Min"]

def max_word_length(game):
    return settings(game).get_word_length()["Max"]

def min_word_length(game):
    return settings(game).get_word_length()["Min"]

def default_guesser_life(game):
    return settings(game).get_guesser_life()

def do_turn_order(game):
    return settings(game).get_do_turn_order()

def is_visible(game):
    return settings(game).get_is_visible()
