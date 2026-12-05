import random

import Server.Util.Helper.GameHelper as GameHelper
import Server.Util.Helper.PlayerHelper as PlayerHelper
import Server.Util.Helper.ClientHelper as ClientHelper

from Server.Shared import Games

from Server.Const.Const import *
from Server.Log.Logger  import log
from Server.DatabaseServerice import Services

def _broadcast_game_over(game):
    Services.Game.interrupt(game)
    import Server.Main.Handle.Game as GameHandler
    body = GameHandler.response_body_game_over_client()
    body["GameOver"] = True
    GameHandler.game_over(None, game, body)

def _return_lobby(game):
    """return all players in game to lobby"""
    players = GameHelper.players(game)
    Services.Game.interrupt(game)
    GameHelper.reset(game)
    for player in players:
        p_client = PlayerHelper.client(player)
        ClientHelper.send(p_client, CAST_RETURN_TO_LOBBY)

def _lobby_empty(game):
    """check if lobby is empty, if it is remove it from games"""
    if len(GameHelper.players(game)) == 0:
        log(f"lobby ({GameHelper.code(game)}) is empty, removing from games")
        Services.Lobby.end(game)
        GameHelper.is_disbanded(game, True)
        Games.remove_game_safe(game)
        return True
    return False

def _host_transfer(game, hostPlayer=None, _max=2):
    """attempt to transfer host to another player. 
        if host player is given return true when game host
        is not given player"""
    attempCount = 0
    oldHost = GameHelper.host(game)

    # verify there is a player to transfer to
    if len(GameHelper.players(game)) <= 1:
        log(f"not enough players to transfer host", LOG_WARN)
        return False

    # if host player given, verify they are game host
    if hostPlayer is not oldHost:
        log(f"given host player is different from game host")
        return True
    
    while attempCount <= _max:
        attempCount+=1
        log(f"attempting to transfer host, attempt {attempCount}/{_max}")
        if GameHelper.host_transfer(game):
            if (hostPlayer) and (GameHelper.host(game) == hostPlayer):
                log(f"game host the same after transfer", LOG_WARN)
                continue
            log(f"host transfer succesful")
            break
        else:
            log("host transfer attempt failed", LOG_WARN)
    complete = attempCount <= _max
    if complete:
        newHost = GameHelper.host(game)
        log(f"host transfer succesful: {PlayerHelper.name(oldHost)} -> {PlayerHelper.name(newHost)}")
    log(f"host transfer succesful: {complete}")
    return complete

def _disconnect_all(game, r_client):
    """disconect all players from lobby"""
    GameHelper.is_disbanded(game, True)
    _client_leave(r_client, game, doBroadcast=False)
    for player in GameHelper.players(game):
        p_client = PlayerHelper.client(player)
        log(f"disconnecting player ({PlayerHelper.name(player)}) ({ClientHelper.id(p_client)}) from lobby")
        _client_leave(p_client, game, doBroadcast=False, sendResponse=False)
        ClientHelper.send(p_client, CAST_LOBBY_DISCONNECT)

def _client_leave(client, game, doBroadcast=True, sendResponse=True):
    """remove client from game"""
    player = GameHelper.player_from_client(game, client)
    p_name = PlayerHelper.name(player)
    c_id = ClientHelper.id(client)

    Services.Players.leave(game, player)
    GameHelper.remove_player(game, player)
    ClientHelper.update_state(client, CLIENT_STATE_MAIN_MENU)

    if sendResponse:
        ClientHelper.send(client, RESP_OK_GLOBAL, msg="removed from lobby")

    log(f"player ({p_name}), {c_id}) left lobby ({GameHelper.code(game)})")
    log(f"players remaining: {GameHelper.players(game)}")

    if (not _lobby_empty(game)) and (doBroadcast):
        GameHelper.player_broadcast(game, CAST_PLAYER_LEFT, msg=f"player {p_name} has left the lobby")

def _leave_lobby(client, player, game):
    """disconnect client from current lobby"""
    if not _host_transfer(game, player):
        _disconnect_all(game, client)
        return
    _client_leave(client, game)

def _transfer_role_selctor(game, fromPlayer):
    log("attempting to transfer player role")
    players = GameHelper.players(game)
    random.shuffle(players)
    complete = False
    toPlayer = None
    roleCode, roleName = (GAME_ROLE_HOST, GAME_ROLE_MSG.get(GAME_ROLE_HOST))
    for player in players:
        if player == fromPlayer:
            continue
        else:
            PlayerHelper.set_role(player, roleCode)
            PlayerHelper.set_role(fromPlayer, None)
            complete = True
            toPlayer = player
            break
    if complete:
        GameHelper.set_active_players(game, [toPlayer])
        bod = {
            "NewRole": None,
            "Transfer": {
                "Role":  roleName,
                "From":  PlayerHelper.name(fromPlayer),
                "To":    PlayerHelper.name(toPlayer)
            }
        }
        GameHelper.player_broadcast(
            game, CAST_TRANSFER_ROLE_SELECTOR, bod, None, 
            [PlayerHelper.client(fromPlayer), PlayerHelper.client(toPlayer)]
        )
        bod["NewRole"] = roleName
        ClientHelper.send(PlayerHelper.client(toPlayer), CAST_TRANSFER_ROLE_SELECTOR, bod)
    return complete


def _leave_game(client, player, game):
    """disconnect client from active game"""
    if not _host_transfer(game, hostPlayer=player):
        _disconnect_all(game, client)
        return

    if GameHelper.is_game_over(game):
        _client_leave(client, game)
    else:
        role = PlayerHelper.role(player)
        gameState = GameHelper.state(game)

        log(f"client leave, game state: {gameState}, role: {role}")
        # check if player is leaving when they need to select word
        if (gameState == GAME_STATE_SELECTOR) and (role["Code"] == GAME_ROLE_HOST):
            if not _transfer_role_selctor(game, player):
                _return_lobby(game)
                return

        # check is player is active and remove them from active players if they are
        if GameHelper.is_player_active(game, player):
            log(f"player ({PlayerHelper.name(player)}) is active in game, removing from active players")
            GameHelper.remove_active_player(game, player)
        _client_leave(client, game)

        if (
            GameHelper.state(game) == GAME_STATE_GUESSER
            and not GameHelper.any_player_active(game)
        ):
            if GameHelper.players(game):
                _broadcast_game_over(game)
                _return_lobby(game)
            return

        # check if only one player left in game
        if len(GameHelper.players(game)) == 1:
            _return_lobby(game)

def client_leave(client, game):
    player = GameHelper.player_from_client(game, client)
    c_state  = ClientHelper.state(client)   
    if c_state == CLIENT_STATE_LOBBY:
        _leave_lobby(client, player, game)
    elif c_state == CLIENT_STATE_GAME:
        _leave_game(client, player, game)
    else:
        log(f"client ({ClientHelper.id(client)}) has invalid state ({c_state}) for leaving")
        ClientHelper.send_err(client, RES_ERR_GENERIC, "client is not in lobby or game")
