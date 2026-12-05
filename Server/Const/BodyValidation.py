from Server.Const.Shared import (
    USER_LOGIN_TMP, 
    MAIN_MENU_CREATE_GAME,
    MAIN_MENU_JOIN_GAME,
    GLOBAL_MSG_LOBBY,
    GAME_SET_WORD,
    GAME_SET_GUESS
)

from Server.Const.Settings import (
    TYPE_STR_STR, TYPE_STR_INT
)

#######################################
    # EXPECTED REQUEST BODIES
################################
REQ_EXPECTED_BODY = {
    # user login
    USER_LOGIN_TMP: {
        "Username": {
            "Type": TYPE_STR_STR,
            "Optional": False,
            "Children": {},
        }
    },
    # create game
    MAIN_MENU_CREATE_GAME: {
        "Mode": {
            "Type": TYPE_STR_INT,
            "Children": {},
            "Optional": False
        },
        "Visibility": {
            "Type": TYPE_STR_INT,
            "Children": {},
            "Optional": True
        },
        "MaxPlayers": {
            "Type": TYPE_STR_INT,
            "Children": {},
            "Optional": True
        },
        "StartingLives": {
            "Type": TYPE_STR_INT,
            "Children": {},
            "Optional": True
        },
        "MinWordLength": {
            "Type": TYPE_STR_INT,
            "Children": {},
            "Optional": True
        },
        "MaxWordLength": {
            "Type": TYPE_STR_INT,
            "Children": {},
            "Optional": True
        }
    },
    ####################
    # join game
    ####################
    MAIN_MENU_JOIN_GAME: {
        "Code": {
            "Type": TYPE_STR_STR,
            "Optional": False,
            "Children": {}
        }
    },
    ####################
    # global message
    ####################
    GLOBAL_MSG_LOBBY: {
        "Message": {
            "Type": TYPE_STR_STR,
            "Optional": False,
            "Children": {}
        }
    },
    ####################
    # game set guess
    ####################
    GAME_SET_GUESS: {
        "Guess": {
            "Type": TYPE_STR_STR,
            "Optional": False,
            "Children": {}
        }
    },
    ####################
    # game set word
    ####################
    GAME_SET_WORD: {
        "Word": {
            "Type": TYPE_STR_STR,
            "Optional": False,
            "Children": {}
        }
    }
}