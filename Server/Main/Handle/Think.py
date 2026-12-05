import threading, traceback, json

import Server.Main.Handle.Game    as Game
import Server.Main.Handle.Login   as Login
import Server.Main.Handle.Lobby   as Lobby
import Server.Main.Handle.Main    as MainMenu
import Server.Main.Handle.Global  as Global

from Server.Const.Const   import *
from Server.Const.Server  import *

from Server.Shared import Games

from Server.Log.Logger import log, LOG_OUTPUT_DIR

import Server.Util.RequestUtil           as RequestUtil
import Server.Util.Helper.ClientHelper   as ClientHelper
import Server.Util.Helper.GameHelper     as GameHelper
import Server.Util.LeaveUtil             as LeaveUtil

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _cleanup_client(client):
    log(f"client {client.addr} disconnected", logSeverity=LOG_ERROR)
    game = Games.get_game_safe(ClientHelper.game_code(client))
    if game is not None:
        LeaveUtil.client_leave(client, game)
    ClientHelper.update_state(client, CLIENT_STATE_MAIN_MENU)

def user_login(client, state, threadId, addr):
    # user login handle
    if state == CLIENT_STATE_LOGIN:
        log(f"calling init handler for client connection", LOG_DEBUG, threadId, addr)
        return Login.username(client, threadId, addr)
    else:
        return None

def _read_request(request):
    return (
        request["Header"]["Size"], 
        request["Header"]["Type"], 
        request["Header"]["Action"], 
        request["Body"]
    )

def _validate_body(client, action, body):
    bodyInfo = RequestUtil.validate_body(action, body)
    # request is valid if body is not missing a required type or value
    isValid = (
        (len(bodyInfo[R_MISSING_KEY_ARR]) == 0) 
        and (len(bodyInfo[R_VAL_TYPE_ARR]) == 0)
    )
    if not isValid:
        log(f"body info not valid,\n{json.dumps(bodyInfo, indent=4)}")
        ClientHelper.send_err(
            client, RES_ERR_BODY_IMPROPER_DATA
        )
        return False
    return True

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > REQUEST HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _request_main_menu(client, action, _type, body):
    """call handle for main menu request"""
    log(f"calling main menu handler")
    client = MainMenu.handle(client, action, _type, body)

def _request_global(client, action, _type, state, game):
    """call handle for global request"""
    log(f"calling global handler")
    client = Global.handle(client, action, _type, state, game)

def _request_game(client, game, player, action, body):
    """call handle for game request"""
    log(f"calling game handler")
    g_state = GameHelper.state(game)
    g_mode  = GameHelper.mode(game)["Code"]
    client = Game.handle(
        client, game, player, g_state, g_mode, body, action
    )

def _request_lobby(client, game, player, action):
    """call handle for lobby request"""
    log(f"calling lobby handler")
    client = Lobby.handle(client, game, player, action)

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > REQUEST ERROR HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _invalid_request(client):
    log("something went wrong when parsing request",
    LOG_WARN)
    ClientHelper.send_err(client, RES_ERR_READING_REQUEST)
    
def _invalid_request_type(client, state):
    log(f"client state ({state}) does not match request type",
        LOG_WARN)
    ClientHelper.send_err(client, RES_ERR_INVALID_CLIENT_STATE)

def _invalid_player(client):
    log(f"player could not be found", LOG_WARN)
    ClientHelper.send_err(client, RES_ERR_GENERIC)

def _invalid_game(client):
    log(f"game could not be found", LOG_WARN)
    ClientHelper.send_err(client, RES_ERR_GENERIC)

def _invalid_request(client):
    log(f"client request type could not be verified", LOG_WARN)
    ClientHelper.send_err(client, RES_ERR_HEADER_ACTION)

def _invalid_client_state(client):
    log(f"client disconnected", LOG_ERROR)
    ClientHelper.update_state(client, CLIENT_STATE_INACTIVE)

def _invalid_action(client):
    log(f"request actions could not be verified", LOG_WARN)
    ClientHelper.send_err(client, RES_ERR_HEADER_ACTION)


#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > MAIN CLIENT HANDLER
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def handle_client(client):
    """Handles incoming client connection"""

    # get client socket info
    addr = client.get_addr()
    threadId = threading.get_ident()
    clientSocket = client.get_socket()
    log(f"new connection from {addr}")

    # set initial client sate
    ClientHelper.update_state(client, CLIENT_STATE_LOGIN)
    c_state = client.get_curr_state()

    # ask user to login
    log(f"attempting to login new client", threadId, addr)
    client = user_login(client, c_state, threadId, addr)
    if client == None:
        log("client login failed", LOG_ERROR)
        _cleanup_client(client)
        return

    try:
        # start waiting for incoming request
        while True:
            # save request, verify, and parse client request
            try:
                request = client.wait_for_request()
            except OSError as error:
                log(
                    f"client socket failed; cleaning up: {error}",
                    logSeverity=LOG_WARN,
                )
                _cleanup_client(client)
                break

            if not request:
                _cleanup_client(client)
                break

            # verify request was parsed
            parsedRequest = RequestUtil.parse(request)
            if parsedRequest == None:
                _invalid_request(client)
                continue

            log(f"CLIENT REQUEST RECEIVED")

            # save request info
            r_size, r_type, r_action, r_body = _read_request(parsedRequest)
            log(f"size:{r_size}  type:{r_type}  action:{r_action}  body:{r_body}")

            # check for game
            game = Games.get_game_safe(client.get_curr_game_safe())
            g_state = None

            # save player information if game exists
            if game != None:
                player = GameHelper.player_from_client(game, client)
                g_state = GameHelper.state(game)

            c_state = client.get_curr_state()

            # validate client request
            code, msg = RequestUtil.validate(
                r_size, r_type, r_action, r_body, c_state, g_state
            )
            if code != RESP_OK_GENERIC:
                ClientHelper.send_err(client, code)
                continue

            # validate action exists
            if r_action in REQ_EXPECTED_BODY:
                if not _validate_body(client, r_action, r_body):
                    continue

            # save previous client state and get new client state
            c_state = client.get_curr_state()
        
            # verify client state
            if not c_state:
                _invalid_client_state(client)
                break

            # verify request type exists for client state
            if c_state not in STATE_REQUEST_TYPES.keys():
                _invalid_request_type(client, c_state)
                continue

            # check for menu commands
            if r_type == REQ_TYPE_MAIN_MENU:
                _request_main_menu(client, r_action, r_type, r_body)
                continue

            # check for global request
            if r_type == REQ_TYPE_GLOBAL:
                _request_global(client, r_action, r_type, c_state, game)
                continue

            # verify game exists
            if game is None:
                _invalid_game(client)
                continue

            # verify player exists
            if player is None:
                _invalid_player(client)
                continue

            # verify game request
            if r_type not in (REQ_TYPE_GAME, REQ_TYPE_LOBBY):
                _invalid_request(client)
                continue

            # get valid actions based on player role / game state
            actions = RequestUtil.get_game_action(player, r_type, game)

            # verify actions
            if actions is None:
                _invalid_action(client)
                continue

            # check for game request
            if r_type == REQ_TYPE_GAME:
                _request_game(client, game, player, r_action, r_body)
                continue
            # check for lobby request
            if r_type == REQ_TYPE_LOBBY:
                _request_lobby(client, game, player, r_action)
                continue

            # no valid client request
            log(f"something went wrong with the client request", LOG_WARN)
            ClientHelper.send_err(client, RES_ERR_GENERIC)
    except Exception as e:
        log(f"An error occurred: {e}", LOG_ERROR)
        traceback.print_exc()
        crash_log_path = LOG_OUTPUT_DIR / "crash.log"
        with open(crash_log_path, "a", encoding="utf-8") as crashLog:
            traceback.print_exc(file=crashLog)
    finally:
        clientSocket.close()
 
