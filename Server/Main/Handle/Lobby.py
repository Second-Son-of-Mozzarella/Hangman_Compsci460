import random

from Server.Const.Shared import *
from Server.Const.Server import *

from Server.Log.Logger import log

import Server.Util.Helper.GameHelper    as GameHelper
import Server.Util.Helper.ClientHelper  as ClientHelper
import Server.Util.Helper.PlayerHelper  as PlayerHelper
from Server.DatabaseServerice import Services

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _assign_player_roles(players, mode):
    # loop through all players
    # select random player to be "selector"
    hostIndex = random.randint(0, len(players) - 1)
    log(f"host index: {hostIndex}")
    for i, player in enumerate(players):
        if mode == GAME_MODE_VS and i == hostIndex:
            role = GAME_ROLE_HOST
        else:
            role = GAME_ROLE_GUESSER
        # update player role and player state
        PlayerHelper.set_role(player, role)

def _start_game(game, client):
    """Start game for all players in game"""
    log(f"attempting to start game",
        LOG_DEBUG)
    
    GameHelper.randomize_players(game)

    mode    = GameHelper.mode(game)["Code"]
    players = GameHelper.players(game)

    # verify player counts
    p_max = GameHelper.max_players(game)
    p_min = GameHelper.min_players(game)

    p_count = len(players)

    if p_count > p_max or p_count < p_min:
        log(f"{"too many" if p_count > p_max else "not enough"} players to start game", LOG_WARN)
        ClientHelper.send_err(client, RES_ERR_START_PLAYER_COUNT)
        return False

    gameValid = False
    activePlayers = []

    if mode == GAME_MODE_VS:
        log("starting VS game")
        # set game state to selector choosing word
        GameHelper.update_game_state(game, GAME_STATE_SELECTOR)

        # find selector and make them active player
        for player in players:
            # set host as active player
            if PlayerHelper.role(player) == GAME_ROLE_HOST:
                activePlayers = [player]
                break
        gameValid = True
    elif mode == GAME_MODE_DUAL or mode == GAME_MODE_SOLO:
        log("starting DUAL/SOLO game")
        activePlayers = players
        
        # set word for players to guess
        secretWord = GameHelper.generate_secret_word()
        log(f"setting secret word for game: {secretWord}")
        GameHelper.set_secret_word(game, secretWord)

        # update game state
        GameHelper.update_game_state(game, GAME_STATE_GUESSER)
        gameValid = True
    else:
        log(f"invalid game mode ({mode}), expected ({GAME_MODE_VS}, {GAME_MODE_DUAL}, {GAME_MODE_SOLO})", LOG_WARN)

    GameHelper.set_active_players(game, activePlayers)
    GameHelper.randomize_active_players(game)

    if gameValid:
        starting_lives = GameHelper.default_guesser_life(game)
        for player in players:
            PlayerHelper.set_default_life(player, starting_lives)
            PlayerHelper.set_life(player, starting_lives)

        GameHelper.update_player_state_all(game, CLIENT_STATE_GAME)
        _assign_player_roles(players, mode)
        Services.Game.start(game)
        return True

    return False

def _broadcast_game_start(game):
    players = GameHelper.players(game)
    mode = GameHelper.mode(game)["Name"].lower()
    settings = game.get_settings_safe()
    word_length = settings.get_word_length()
    for player in players:
        role = PlayerHelper.role(player)
        other_player_names = [
            PlayerHelper.name(other_player)
            for other_player in players
            if other_player != player
        ]
        body = {
            "Role": role,
            "Players": other_player_names,
            "Mode": mode,
            "Lives": settings.get_guesser_life(),
            "MinWordLength": word_length["Min"],
            "MaxWordLength": word_length["Max"],
        }
        ClientHelper.send(PlayerHelper.client(player), CAST_GAME_START, body)
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > LOBBY ACTION HANDLERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _action_host_start_game(client, game):
    """Player action - force start game (HOST ONLY):
    force start the game if the requesting player is host"""
    if GameHelper.is_host(game, client): 
        if _start_game(game, client):
            ClientHelper.send(client, RES_OK_FORCE_START_GAME)
            _broadcast_game_start(game)
    else:
        ClientHelper.send_err(client, RES_ERR_NOT_HOST)

    return client

def _action_ready_up(client, game):
    """Player request action - ready up:
    ready up the client and checks if all players are ready for game to start"""
    PlayerHelper.set_ready(GameHelper.player_from_client(game, client), True)
    if GameHelper.all_players_ready(game):
        ClientHelper.send(client, RESP_OK_LOBBY_READY_UP_START)
        log(f"all players ready, starting game")
        if _start_game(game, client):
            _broadcast_game_start(game)
    else: 
        log(f"players stil need to ready up")
        ready = 0
        notReady = 0
        for p in GameHelper.players(game):
            if PlayerHelper.ready(p):
                ready+=1
            else:
                notReady+=1
        bod = {
            "Ready": ready,
            "NotReady": notReady
        }
        ClientHelper.send(client, RES_OK_LOBBY_READY_UP_WAIT ,bod)
        GameHelper.player_broadcast(game, CAST_PLAYER_READY_UP, bod, None, [client])

    return client 

def _action_view_players(client, game):
    """Return the names of players currently in the lobby."""
    players = GameHelper.player_name_list(game)
    ClientHelper.send(client, RESP_OK_LOBBY, {"Players": players})
    return client

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > LOBBY REQUEST HANDLER
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def handle(client, game, player, r_action):
    """Lobby handler function"""
    # check lobby action
    if r_action == LOBBY_START_GAME:
        # player action, host force start
        client = _action_host_start_game(client, game)
    elif r_action == LOBBY_READY_UP:
        # player action, ready up
        client = _action_ready_up(client, game)
    elif r_action == REQ_ACT_VIEW_PLAYERS:
        client = _action_view_players(client, game)
    else:
        log(f"invalid lobby action")
        ClientHelper.send_err(client, RES_ERR_HEADER_ACTION)
    return client


