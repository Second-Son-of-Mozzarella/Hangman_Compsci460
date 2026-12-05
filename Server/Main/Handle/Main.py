import Server.Shared.Games as Games

import Server.Util.Helper.GameHelper    as GameHelper
import Server.Util.Helper.ClientHelper  as ClientHelper

from Server.Main.Class.Game import Game

from Server.Const.Server import *

from Server.Log.Logger import log
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _join_game(client, game):
    """helper - handle client attempting to join a given game"""
    # verify the game is visible and available
    if game is None:
        log("GAME JOIN INVALID - NO GAME", LOG_WARN)
        ClientHelper.send_err(client, RES_ERR_GAME_INVALID)
        return False
    
    g_code = game.get_code_safe()
    if not GameHelper.is_visible(game):
        log(f"GAME JOIN INVALID : {g_code}", LOG_WARN)
        ClientHelper.send_err(
            client, code=RES_ERR_GAME_CODE_NOT_FOUND, msg="game could not be found"
        )
        return False
    if GameHelper.state(game) == GAME_STATE_GUESSER:
        ClientHelper.send_err(client, RES_ERR_INVALID_GAME_STATE)
        return False

    # attempt to add player to game
    log(f"attempting to add client to game")
    if not GameHelper.try_add_player_from_client(game, client):
        log(f"could not add player to game. code: {g_code}")
        ClientHelper.send_err(client, code=RES_ERR_GAME_FULL)
        return False

    # get players currently in the game
    log(f"getting player names")
    players = GameHelper.player_name_list(game)

    r_body = {
        "Players": players, 
        "GameCode": g_code,
        "Message": "Successfully joined game"
    }
    # respond to client with players in game and game code
    ClientHelper.send(client, RESP_OK_MAIN_MENU, r_body)

    # broadcast client join to other players in lobby
    player = GameHelper.player_from_client(game, client)
    r_body["Message"] = f"{player.get_name_safe()} joined the game"
    GameHelper.player_broadcast(
        game,
        body=r_body,
        msg=r_body["Message"],
        code=CAST_PLAYER_JOIN,
        c_ignore=[client],
    )

    # set the current game state and code for client
    log(f"game succesfully joined. code: {g_code} new state: {CLIENT_STATE_LOBBY}")
    ClientHelper.update_state(client, CLIENT_STATE_LOBBY)
    ClientHelper.update_game_code(client, g_code)
    
    return True

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > MAIN MENU ACTION HANDLERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _action_random_game(client):
    """action handler - join a random game from public"""
    game = GameHelper.get_random_game()
    if game is None:
        log("no valid games to join", LOG_WARN)
        ClientHelper.send_err(client, RES_ERR_NO_VALID_GAMES)
        return client

    if _join_game(client, game):
        log("client succesfully joined random game")
    else:
        log("no valid games to join", LOG_WARN)
    return client

def _action_join_game(client, r_body):
    """action handler - join game with given game code"""
    log(f"client requeting to join game...")

    # parse game code from request and attempt to join game
    try:
        gameCode = r_body["Code"]
    except KeyError:
        log("missing game code in request body", LOG_WARN)
        ClientHelper.send_err(client, RES_ERR_BODY_IMPROPER_DATA)
        return client
    
    _join_game(client, GameHelper.get_game(gameCode))
    return client

def _action_view_games(client):
    """action handler - view all public games"""
    log(f"finding all public and joinable games")

    # gather valid client games codes
    validGameCodes = Games.copy_games_safe()
    body = []
    for code, game in validGameCodes.items():
        g_players = GameHelper.player_name_list(game)
        can_join = GameHelper.can_join(game)
        g_mode = GameHelper.mode(game)["Name"]
        if not can_join:
            continue
        g_info = {
                "Code":code,
                "Players": g_players,
                "Mode": g_mode
            }
        body.append(g_info)
    ClientHelper.send(client, RESP_OK_MAIN_MENU, {"Games":body})
    return client

def _action_create_game(client, mode):
    """Attempt to generate unique game code and create new game"""
    log(f"processing new game request", LOG_DEBUG)

    # attempt to generate unique game code
    try:
        code = GameHelper.generate_unique_game_code()
    except ValueError as e:
        log(f"failed to generate unique game code: {e}", LOG_WARN)
        ClientHelper.send_err(client, RES_ERR_GENERIC)
        ClientHelper.update_client_state(client, CLIENT_STATE_MAIN_MENU)
        return client

    # create a new game obj
    game = Game.game_factory(client, code, mode)

    # add game to all games, then update client game
    Games.add_game(game)
    ClientHelper.update_game_code(client, code)

    # respond ok w/ lobby code
    msg = "Game succesfully created"
    body = {"Mode": GAME_MODE_MSG.get(mode), "LobbyCode": code}
    ClientHelper.send(client, RESP_OK_MAIN_MENU, body, msg)
    
    # Wait for lobby commands
    ClientHelper.update_client_state(client, CLIENT_STATE_LOBBY)
    log(f"game created with code ({code})")
    return client

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > MAIN MENU REQUEST HANDLER
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def handle(client, r_action, r_type, r_body):
    """Main menu handler function"""
    try:
        # process main menu request
        log(f"processing main menu request")

        if r_action == MAIN_MENU_CREATE_GAME:
            # client create game request
            log("MAIN MENU - CREATE GAME REQUEST RECEIVED")
            mode = r_body.get("Mode", GAME_MODE_VS)
            if mode not in (GAME_MODE_VS, GAME_MODE_DUAL, GAME_MODE_SOLO):
                log(f"game mode ({mode}) is not vs({GAME_MODE_VS}), dual({GAME_MODE_DUAL}), or solo ({GAME_MODE_SOLO}) ")
                ClientHelper.send_err(client, RES_ERR_BODY_IMPROPER_DATA, "Unsupported game mode.")
                return client
            client = _action_create_game(client, mode)
        elif r_action == MAIN_MENU_JOIN_GAME:
            # client join game request
            log("MAIN MENU - JOIN GAME REQUEST RECEIVED")
            client = _action_join_game(client, r_body)
        elif r_action == MAIN_MENU_VIEW_GAMES:
            # client view games request
            log("MAIN MENU - VIEW GAMES REQUEST RECEIVED")
            client = _action_view_games(client)
        elif r_action == MAIN_MENU_RANDOM_GAME:
            # client random game request
            log("MAIN MENU - RANDOM GAME REQUEST RECEIVED")
            client = _action_random_game(client)
        else:
            # unkown client action
            log(f"unkown main menu action", LOG_WARN)
            ClientHelper.send_err(client, RES_ERR_GENERIC)
            return client
        
    except Exception as e:
        log(f"error handling client: {e}", LOG_ERROR)
        import traceback
        traceback.print_exc()

    return client