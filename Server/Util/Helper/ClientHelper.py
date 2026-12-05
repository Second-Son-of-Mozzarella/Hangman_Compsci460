from Server.Const.ResponseCodes import *
from Server.Util.RequestUtil import format, get_err_msg

from Server.Const.Shared import CLIENT_STATE_INACTIVE
from Server.Const.Messages import CLIENT_STATE_MESSAGE
from Server.Const.Log import LOG_WARN

from Server.Log.Logger import log

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > SETTER WRAPPERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def update_game_code(client, n_code):
    o_code = client.get_curr_game_safe()
    client.set_curr_game_safe(n_code)
    log(f"UPDATE client game code ({o_code}) -> ({n_code})")

def update_state(client, n_state):
    o_state = client.get_curr_state()
    log(f"UPDATE client state ({o_state}) -> ({n_state})")
    if n_state not in CLIENT_STATE_MESSAGE.keys():
        log(f"client state is not valid", LOG_WARN)
        return None
    client.set_curr_state(n_state)
    return client
    
def update_client_state(client, newState):
    return update_state(client, newState)

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GETTER WRAPPERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def id(client):
    return client.get_id()

def game_code(client):
    return client.get_curr_game_safe()

def state(client):
    return client.get_curr_state()

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > RESPONSE HELPERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def send(client, code, body=None, msg=None):
    if msg is None:
        msg = RES_MSG.get(code, "")
    if body == None:
        body = {}
    body["Message"] = msg
    try:
        client.send_response(format(code, body))
    except OSError as error:
        log(f"client send failed; disconnecting client: {error}", LOG_WARN)
        client.disconnect()
    return client

def send_err(client, code=RES_ERR_GENERIC, msg=None, body=None):
    if msg == None:
        msg = get_err_msg(code)
    return send(client, code, body, msg)

