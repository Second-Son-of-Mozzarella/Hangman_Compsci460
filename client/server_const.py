# Response Codes
## Okay Response Codes
MIN_RESP_OK = 200
MAX_RESP_OK = 299

RESP_OK_GENERIC = 200
RESP_OK_INIT = 201
RESP_OK_MAIN_MENU = 202
RESP_OK_LOBBY = 203
RESP_OK_GAME_ACTION = 204
RESP_OK_GLOBAL = 205


RES_OK_GENERIC = 200
RES_OK_GAME_STARTING = 206
RES_OK_LOBBY_READY_UP_WAIT = 207
RES_OK_FORCE_START_GAME = 208

RES_OK_MSG = {
    RES_OK_GAME_STARTING: "game starting",
    RESP_OK_GENERIC: "success",
    RES_OK_LOBBY_READY_UP_WAIT: "waiting for players to ready up",
    RES_OK_FORCE_START_GAME: "game started",
}

## Broadcast Codes
CAST_GENERIC = 300
CAST_GAME_START = 301
CAST_WORD_CHOSEN = 302
CAST_LOBBY_DISBAND = 303
CAST_GUESSER_START = 304
CAST_POST_GAME = 305
CAST_GUESSER_GUESS = 306
CAST_MESSAGE = 307
CAST_HOST_TRANSFER = 308
CAST_GAME_OVER = 309
CAST_PLAYER_JOIN = 310
CAST_PLAYER_LEFT = 311
CAST_WORD_SELECTED = 312
CAST_TRANSFER_ROLE_SELECTOR = 313
CAST_LOBBY_DISCONNECT = 314
CAST_RETURN_TO_LOBBY = 314

CAST_TRANSFER_HOST = 314
CAST_PLAYER_READY_UP = 315
RES_CAST_MSG = {
    CAST_GENERIC: "generic broadcast",
    CAST_GAME_START: "game started",
    CAST_WORD_CHOSEN: "word chosen",
    CAST_LOBBY_DISBAND: "lobby disbanded",
    CAST_GUESSER_START: "guesser started",
    CAST_POST_GAME: "post game",
    CAST_GUESSER_GUESS: "guesser guessed",
    CAST_MESSAGE: "message",
    CAST_HOST_TRANSFER: "host transferred",
    CAST_GAME_OVER: "game over",
    CAST_PLAYER_JOIN: "player joined",
    CAST_PLAYER_LEFT: "player left",
    CAST_PLAYER_READY_UP: "player ready up",
    CAST_WORD_SELECTED: "word selected",
    CAST_LOBBY_DISCONNECT: "you have been disconnected from the lobby",
    CAST_RETURN_TO_LOBBY: "you have been returned to lobby"
}



## Error Response Codes
RES_ERR_GENERIC = 400
RES_ERR_HEADER_TYPE = 401
RES_ERR_HEADER_ACTION = 402
RES_ERR_USERNAME_CREATE = 403
RES_ERR_START_PLAYER_COUNT = 404
RES_ERR_GAME_ROLE_INVALID = 405
RES_ERR_GUESS_INVALID = 406
RES_ERR_HEADER_SIZE = 407
RES_ERR_BODY_IMPROPER_DATA = 408
RES_ERR_BODY_KEY_MISSING = 409
RES_ERR_USERNAME_MAX_ATTEMPTS = 410
RES_ERR_GAME_CODE_NOT_FOUND = 411
RES_ERR_GAME_FULL = 412
RES_ERR_NO_VALID_GAMES = 413
RES_ERR_NOT_HOST = 414
RES_ERR_INVALID_MSG = 415
RES_ERR_INVALID_CLIENT_STATE = 416
RES_ERROR_NOT_ACTIVE_PLAYER = 417
RES_ERR_PLAYER_INACTIVE = 417
RES_ERR_READING_REQUEST = 418
RES_ERR_GAME_INVALID_PLAYER = 419
RES_ERR_INVALID_WORD = 420
RES_ERR_GAME_INVALID = 421
RES_ERR_INVALID_GAME_STATE = 422
RES_ERR_INVALID_ACTION = 423

### Error Response Code Messages
RES_ERR_MSG = {
    RES_ERR_READING_REQUEST: "There was an error reading the request",
    RES_ERR_BODY_IMPROPER_DATA: "Request body contained malformed data",
    RES_ERR_HEADER_ACTION: "Invalid request type",
    RES_ERR_GAME_INVALID_PLAYER: "Player is not found in game",
    RES_ERR_NOT_HOST: "Player is not the lobby host",
    RES_ERR_INVALID_WORD: "Word is invalid",
    RES_ERR_GUESS_INVALID: "Invalid guess",
    RES_ERR_GENERIC: "Something went wrong",
    RES_ERR_GAME_INVALID: "Invalid game",
    RES_ERROR_NOT_ACTIVE_PLAYER: "Not active player",
    RES_ERR_INVALID_GAME_STATE: "Invalid game state",
    RES_ERR_INVALID_ACTION: "Invalid command action"
}

RES_MSG = RES_OK_MSG | RES_ERR_MSG | RES_CAST_MSG


#==============================
#  Client States
#============================
CLIENT_STATE_INACTIVE  = -1 # client is inactive
CLIENT_STATE_LOGIN     = 0  # client is at the login screen
CLIENT_STATE_MAIN_MENU = 1  # client is at the main menu
CLIENT_STATE_LOBBY     = 2  # client is in the lobby
CLIENT_STATE_GAME      = 3  # client is in the game
CLIENT_STATE_GLOBAL    = 4  # client is in the global state


#==============================
#  State Actions
#============================
USER_LOGIN_TMP     = 5  # user 
USER_LOGIN_ACCOUNT = 6  # user logs in with account


#-------------------------
#    Main Menu [1]
#-----------------------
MAIN_MENU_CREATE_GAME = 7  # user creates a new game
MAIN_MENU_JOIN_GAME   = 8  # user joins an existing game
MAIN_MENU_VIEW_GAMES  = 9  # user views available games
MAIN_MENU_RANDOM_GAME = 10 # user joins a random game

#-------------------------
#    Lobby [2]
#-----------------------
LOBBY_START_GAME  = 11 # user starts the game from the lobby
LOBBY_READY_UP    = 12 # user marks themselves as ready in the lobby

#-------------------------
#    Game [3]
#-----------------------
GAME_SET_WORD  = 13 # user sets the word in the game
GAME_SET_GUESS = 14 # user sets their guess in the game
GAME_INFO      = 15 # user requests game information

#-------------------------
#    Global [4]
#-----------------------
GLOBAL_LEAVE       = 16 # user leaves the game
GLOBAL_MSG_LOBBY   = 17 # user sends a message to the lobby
GLOBAL_MSG_USER    = 18  # user sends a message to another user
GLOBAL_VIEW_MSG    = 19 # user views messages
GLOBAL_VIEW_ONLINE = 20 # user views online users
GLOBAL_CLIENT_INFO = 21 # user requests client information
GLOBAL_QUIT        = 22 # user quits the application

#==============================
#  Game Modes
#============================
GAME_MODE_VS   = 23 # one player selects word while other player guesses word
GAME_MODE_DUAL = 24 # two players take turns guessing randomly selected word
GAME_MODE_SOLO = 25 # single player guesses randomly selected word
GAME_MODE_MSG = {
    GAME_MODE_DUAL: "Dual",
    GAME_MODE_VS: "VS",
    GAME_MODE_SOLO: "Solo"
}
GAME_MODES = [
    GAME_MODE_VS, 
    GAME_MODE_SOLO, 
    GAME_MODE_DUAL
]

