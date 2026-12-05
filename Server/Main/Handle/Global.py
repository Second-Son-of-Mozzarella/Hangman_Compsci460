import random

import Server.Util.Helper.GameHelper    as GameHelper
import Server.Util.Helper.ClientHelper  as ClientHelper
import Server.Util.Helper.PlayerHelper  as PlayerHelper
import Server.Util.LeaveUtil            as LeaveUtil

import Server.Shared.Games as Games

from time import sleep
from Server.Log.Logger import log
from Server.Const.Const import * 
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GLOBAL ACTION HANDLERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _action_view_msg():
    return True
def _action_view_online():
    return True
def _action_leave(client, game):
    """client request to leave current game/lobby"""
    # verify player exists
    player = GameHelper.player_from_client(game, client)
    if GameHelper.player_exists(game, player):
        # save client state  
        LeaveUtil.client_leave(client, game)
    else:
        ClientHelper.send_err(client, RES_ERR_GAME_INVALID_PLAYER)
    return client
def _action_query_valid_actions(client, r_type, c_state, game):
    """Client request, query valid actions"""
    log(f"querying valid actions")
    actionMsg = []
    globalActions = REQ_ACTIONS.get(CLIENT_STATE_GLOBAL).copy()
    stateActions = REQ_ACTIONS.get(c_state).copy()
    if isinstance(stateActions, dict):
        gameState = game.get_game_state_safe() if game is not None else None
        stateActions = stateActions.get(gameState, [])

    for action in globalActions:
        msg = REQ_ACTION_MSG.get(action)
        # actionMsg += f"\nCode: {action}"
        # actionMsg += f"\nMessage: {msg}"
        actionMsg.append({
            "Type": REQ_TYPE_GLOBAL, 
            "Name": "Global",
            "Code":action,
            "Message":msg}
        )
    
    for action in stateActions:
        msg = REQ_ACTION_MSG.get(action)
        # actionMsg += f"\nCode: {action}"
        # actionMsg += f"\nMessage: {msg}"
        actionMsg.append({
            "Type":c_state, 
            "Name": CLIENT_STATE_MESSAGE[c_state],
            "Code":action,
            "Message":msg}
        )

    log(f"state actions: {stateActions}, global actions: {globalActions}")
    ClientHelper.send(client, RESP_OK_GLOBAL, {"Actions":actionMsg, "Type":{"Code":r_type}})

    return client
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GLOBAL HANDLE
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def handle(client, r_action, r_type, c_state, game):
    log(f"global handler called")
    # save default ok response code
    if r_action == GLOBAL_CLIENT_INFO:
        return _action_query_valid_actions(client, r_type, c_state, game)
    elif r_action == GLOBAL_VIEW_MSG:
        return _action_view_msg()
    elif r_action == GLOBAL_VIEW_ONLINE:
        return _action_view_online()
    elif c_state in (CLIENT_STATE_GAME, CLIENT_STATE_LOBBY):
        if game is None:
            ClientHelper.send_err(client, RES_ERR_NO_VALID_GAMES)
            return client
        if r_action == GLOBAL_LEAVE:
            return _action_leave(client, game)
        elif r_action == GLOBAL_MSG_LOBBY:
            pass
            # return _action_leave(client, game)  
    ClientHelper.send_err(client, RES_ERR_INVALID_CLIENT_STATE)
    return client
    