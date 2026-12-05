from Server.Const.Shared         import *
from Server.Const.ResponseCodes  import *
from Server.Const.Settings       import *
from Server.Const.Log            import *


## In-Game Role Codes
GAME_ROLE_HOST = 1
GAME_ROLE_GUESSER = 2


## Request Type Codes
REQ_TYPE_GLOBAL = 0
REQ_TYPE_MAIN_MENU = 1
REQ_TYPE_LOBBY = 2
REQ_TYPE_GAME = 3
REQ_TYPE_LOGIN  = 4


## Command Action Codes
### Init Commands
REQ_ACT_USERNAME_CREATE = 0

### Main Menu Commandsf
REQ_ACT_NEW_GAME = 0
REQ_ACT_JOIN_GAME = 1
REQ_ACT_FIND_GAME = 2
REQ_ACT_RANDOM_GAME = 3

### Lobby Commands
REQ_ACT_VIEW_PLAYERS = 26
REQ_ACT_QUERY_GAME_ROLE = 6
REQ_ACT_READY_UP = 7
REQ_ACT_LEAVE_LOBBY = 8
REQ_ACT_START_GAME = 4

### Game Action Commands
REQ_ACT_SET_WORD = 9
REQ_ACT_SET_GUESS = 10
REQ_ACT_QUERY_GAME_INFO = 11
REQ_ACT_REMATCH = 12
REQ_ACT_QUIT = 13
REQ_ACT_PLAYERS_READY = 14
REQ_ACT_QUERY_PLAYER_INFO = 16
REQ_ACT_GUESS_LETTER = 17

REQ_ACT_QUERY_CLIENT_STATE = 21
REQ_ACT_QUERY_ACTIONS = GLOBAL_CLIENT_INFO
REQ_ACT_LEAVE = GLOBAL_LEAVE
REQ_ACT_MSG = GLOBAL_MSG_LOBBY

REQ_ACTION_MSG = {
    MAIN_MENU_CREATE_GAME: "Start a new game",
    MAIN_MENU_JOIN_GAME: "Join a game lobby (Code:\{game_code\}})",
    MAIN_MENU_VIEW_GAMES: "Get a list of all joinable games",
    MAIN_MENU_RANDOM_GAME: "Join a random game from joinable games",

    LOBBY_START_GAME: "(HOST ONLY) Start the current game",
    LOBBY_READY_UP: "Ready up",
    
    GLOBAL_CLIENT_INFO: "Get available actions",
    GLOBAL_LEAVE: "Leave the current lobby or game",
    GLOBAL_MSG_LOBBY: "Send a message to players in the current game",

    GAME_SET_WORD: "(HOST ROLE ONLY) Set the word for guessers to guess (Word:\{secret_word\})",
    GAME_SET_GUESS: "(GUESSER ROLE ONLY) Guess a letter in the secret word (Guess:\{letter_guess\})"
}

GAME_WAIT = 5
SETTER_WORD = 6
GUESS_WORD = 7

GAME_QUERY_INFO = 8
GAME_GUESS_LETTER = 9
# Game States
GAME_STATE_INACTIVE = 19
GAME_STATE_PRE = 20
GAME_STATE_SELECTOR = 21
GAME_STATE_GUESSER = 22




R_IS_VALID = "IsValid"
R_MESSAGE = "Message"
R_VAL_TYPE_ARR = "ValueTypeErrs"
R_MISSING_KEY_ARR = "MissingKeys"
R_ERROR_CODE = "ErrorCode"
R_VALID_KEYS = "ValidKeys"




STATE_REQUEST_TYPES = {
    CLIENT_STATE_MAIN_MENU: REQ_TYPE_MAIN_MENU,
    CLIENT_STATE_LOBBY:     REQ_TYPE_LOBBY,
    CLIENT_STATE_GAME:      REQ_TYPE_GAME,
    CLIENT_STATE_LOGIN:     REQ_TYPE_LOGIN
}

STATE_OK_RESPONSE = {
    CLIENT_STATE_MAIN_MENU: RESP_OK_MAIN_MENU,
    CLIENT_STATE_LOBBY:     RESP_OK_LOBBY,
    CLIENT_STATE_GAME:      RESP_OK_GAME_ACTION
}

REQ_ACTIONS = {
    CLIENT_STATE_MAIN_MENU: [
        MAIN_MENU_CREATE_GAME,
        MAIN_MENU_JOIN_GAME,
        MAIN_MENU_VIEW_GAMES,
        MAIN_MENU_RANDOM_GAME
    ],
    CLIENT_STATE_GLOBAL: [
        GLOBAL_CLIENT_INFO,
        GLOBAL_LEAVE,
        GLOBAL_MSG_LOBBY,
        REQ_ACT_QUERY_CLIENT_STATE
    ],
    CLIENT_STATE_LOBBY: [
        LOBBY_START_GAME,
        LOBBY_READY_UP,
        REQ_ACT_VIEW_PLAYERS,
    ],
    CLIENT_STATE_GAME: {
        GAME_STATE_PRE: [],
        GAME_STATE_GUESSER: [
            GAME_SET_GUESS
        ],
        GAME_STATE_SELECTOR: [
            GAME_SET_WORD
        ],
        GAME_STATE_INACTIVE: []
    },
    CLIENT_STATE_LOGIN: [
        USER_LOGIN_TMP
    ]
}