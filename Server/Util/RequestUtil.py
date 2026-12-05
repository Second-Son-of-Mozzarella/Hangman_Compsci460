from Server.Const.Const import *

from Server.Log.Logger import log

import Server.Util.Helper.GameHelper as GameHelper

import json

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > PRIVATE HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _get_type_str(ent):
    return type(ent).__name__

def _request_size(expect, actual):
    if expect == actual:
        return True, ""
    return False, f"request body size mismatch, header: {expect}\tbody: {actual}"

def _get_lobbby_action(h_player, client): 
    h_id = h_player.get_client_safe().get_id()
    c_id = client.get_id()

    actions = [LOBBY_READY_UP, REQ_ACT_VIEW_PLAYERS]

    if h_id == c_id:
        actions.append(LOBBY_START_GAME)

    return actions

def _get_game_action(state, mode, role):
    actions = []

    if mode not in GAME_MODES:
        log(f"unkown game mode",
            LOG_WARN)
        return None

    if (mode == GAME_MODE_VS) and (
            state == GAME_STATE_SELECTOR) and (
                role == GAME_ROLE_HOST):
            actions.append(GAME_SET_WORD)
    elif state == GAME_STATE_GUESSER:
        actions.append(GAME_SET_GUESS)
    else:
        log(f"unkown game state",
            LOG_WARN)
        return None
    return actions

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > PUBLIC HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def get_err_msg(code):
    """return error message for given code, defaulting to generic 
    message"""
    return RES_ERR_MSG.get(code, RES_ERR_MSG.get(RES_ERR_GENERIC))

def format(code, body = {}):
    """format request string response"""
    bodyStr = json.dumps(body)
    bodySize = len(bodyStr.encode("utf-8"))
    return f"Size:{bodySize}\tCode:{code}\n{bodyStr}"

def get_game_action(player, r_type, game):   
    """get valid game actions for given command type""" 
    # get and validate player client
    p_client = player.get_client_safe()
    if p_client is None:
        log(f"PLAYER DOES NOT EXIST", LOG_ERROR)
        return None
    
    # get request types for specific game state
    if r_type == CLIENT_STATE_GAME:
        # save and verify player role
        p_role = player.get_role_safe()

        # player is not found
        if p_role is None:
            log(f"player role not found",
                LOG_ERROR)
            return None
        
        state = game.get_game_state_safe()
        mode = game.get_game_mode_safe()

        sharedActions = [GAME_INFO]
        activePlayer = game.activePlayers.get_head()

        if activePlayer is None:
            log("No active player is set for the game.", LOG_ERROR)
            return sharedActions

        activePlayerClient = activePlayer.get_client_safe()
        if activePlayerClient is None:
            log("Active player has no client.", LOG_ERROR)
            return None

        activePlayerId = activePlayerClient.get_id()
        p_clientId = p_client.get_id()
        isActivePlayer = activePlayerId == p_clientId

        if not isActivePlayer:
            return sharedActions
        
        n_actions = _get_game_action(state, mode, p_role)
        if n_actions != None:
            sharedActions.extend(n_actions)
        return sharedActions
    elif r_type == CLIENT_STATE_LOBBY:
        return _get_lobbby_action(player,p_client)

    return None 

def validate_body(action, body, resp=None, parent=None, expectedBody=None):
    """validate body has expected actions for request type, keys, and value types"""
    log(f"Validating request body for action {action}")
    log(f"request body: {body}")

    # check for parent and response initialization
    if parent is None:
        parent = []
    if resp == None:
        resp = {
                R_VALID_KEYS: [],
                R_VAL_TYPE_ARR: [],
                R_MISSING_KEY_ARR: [],
                R_ERROR_CODE: RES_ERR_BODY_IMPROPER_DATA            
            }
        
    # get expected body for the action if not provided
    if expectedBody is None:
        if action in REQ_EXPECTED_BODY.keys():
            expectedBody = REQ_EXPECTED_BODY[action]
        else:
            return resp
        
    log(f"expected body: {expectedBody}")

    # loop through expected body keys
    for key in expectedBody:
        # get the expected value for the current key
        val = expectedBody[key]
        
        # get the children for the current key
        children = val["Children"]
        
        # check if the current key has children and validate them recursively
        if len(children) > 0:
            # children found
            log(f"Children found for key ({key}): {json.dumps(children, indent=4)}")

            if key in body:
                # if the key is present in the body, validate its children recursively
                log(f"validating keys children..")
                resp = validate_body(
                    action, body[key], resp, parent + [key], expectedBody=children
                )
            elif not val["Optional"]:
                log("missing required key...", LOG_WARN)
                resp[R_MISSING_KEY_ARR].append({
                    "Key": key,
                    "Parents": parent.copy()
                })

            # return the response after handling children
            return resp
        else:
            # no children found, proceed to validate the current key
            log(f"\nChildren for expected body key {key}: {json.dumps(children, indent=4)}")
            
            # save expected body info
            isOptional   = val["Optional"]
            expectedType = val["Type"]
            
            log(f"validate body key ({key}) is optional: {isOptional}, expected type: {expectedType}")

            # check if the key is missing from the body
            if key not in body:
                if isOptional:
                    # if the key is optional, skip validation
                    log(f"optional key ({key}) not found")
                else:
                    # if the key is required, add it to the missing key array
                    log(f"body missing required key ({key})", LOG_WARN)
                    resp[R_MISSING_KEY_ARR].append({
                        "Key": key,
                        "Parents": parent.copy()
                    })
                # skip to the next key after handling a missing key
                continue
            
            log(f"Key ({key}) found in body: {body}")

            # get the expected value type for key
            v_type = _get_type_str(body[key])
            log(f"Value type for key ({key}): {v_type}, expected type: {expectedType}")
            
            # validate the value type for key
            if expectedType == TYPE_STR_INT:
                # if the expected type is integer, try to convert the value to integer
                try:
                    log(f"attempting to convert key ({body[key]}) to {expectedType}")
                    converted = _get_type_str(int(body[key]))
                    validType = converted == expectedType
                    log(f"type match: {validType}")
                except (TypeError, ValueError):
                    log(f"Failed to convert value for key ({key}) to integer", LOG_WARN)
                    resp[R_VAL_TYPE_ARR].append({
                        "Key": key,
                        "Val": {
                            "Input": body[key],
                            "Type": {
                                "Expected": expectedType,
                                "Actual": v_type
                            }
                        },
                        "Parents": parent.copy()
                    })
                    continue
            else:
                # default to string
                validType = v_type == expectedType

            # check if value type is valid
            if validType:
                # add valid key to response
                validKey = {
                    "Key": key,
                    "Val": {
                        "Input": body[key],
                        "Type": v_type
                    },
                    "Parents": parent.copy(),
                    "Optional": isOptional
                }

                log(f"checking new valid key: {validKey}")
                
                # check if valid key is already in response
                if validKey in resp[R_VALID_KEYS]:
                    # skip if valid key is already in response
                    log(f"valid key already in response",
                        LOG_WARN)
                    continue
                
                # add valid key to response
                resp[R_VALID_KEYS].append(validKey)
            else:
                resp[R_VAL_TYPE_ARR].append({
                    "Key": key,
                    "Val": {
                        "Input": val,
                        "Type": {
                            "Expected": expectedType,
                            "Actual": v_type
                        }
                    },
                    "Parents": parent.copy()
                })
    return resp
    
def validate(r_size, r_type, r_action, r_body, c_state, g_state=None):
    # get body size validation
    validSize, msg = _request_size(
        r_size, 
        len(json.dumps(r_body))
    )

    # verify body size
    if not validSize:
        log(f"request has invalid size",
            LOG_WARN)
        return RES_ERR_HEADER_SIZE, msg

    # verify request type exists
    if not (r_type in REQ_ACTIONS.keys()):
        log(F"request has invalid type ({r_type})",
            LOG_WARN)
        return RES_ERR_HEADER_TYPE, f"request has invalid request type: {r_type}"

    # check global and request actions
    log(f"checking request action ({r_action})...")
    globalActions = REQ_ACTIONS[CLIENT_STATE_GLOBAL]

    # check for game-states if client is in game
    stateActions = REQ_ACTIONS[c_state]
    if c_state == CLIENT_STATE_GAME and g_state:
        log(f"client is in game, game state ({g_state})")
        try:
            stateActions = stateActions[g_state]
        except KeyError:
            log(f"request has invalid game state ({g_state})", LOG_ERROR)
            return RES_ERR_HEADER_TYPE, f"request has invalid game state: {g_state}"

    log(f"global actions: {globalActions} | state actions: {stateActions}")

    if r_action in globalActions or r_action in stateActions:
        log(f"request action in global or state actions")
        return RESP_OK_GENERIC, ""
    else:
        log(f"something went wrong while validating request",
            LOG_WARN)
        return RES_ERR_GENERIC, "Something went wrong"

def parse(request):
    """parse server requeset from client"""
    parsedRequest = {
        "Header": {
            "Size": 0,
            "Type": "",
            "Action": ""
        },
        "Body": {}
    }
    splitRequest = request.split('\n')

    header = splitRequest[0]
    splitHeader = header.split('\t')

    try:
        parsedRequest["Header"]["Action"] = int(splitHeader[2].split(':')[1])
        parsedRequest["Header"]["Type"]   = int(splitHeader[1].split(':')[1])
        parsedRequest["Header"]["Size"]   = int(splitHeader[0].split(':')[1])
    except ValueError as e:
        log(f"Error parsing client request header: {e}",
            LOG_ERROR)
        return None

    body = splitRequest[1]
    parsedRequest["Body"] = json.loads(body)
    log(f"parsed request:\n{parsedRequest}")
    return parsedRequest
