from Server.Const.Server import GAME_ROLE_GUESSER, GAME_ROLE_HOST
from Server.Const.Shared import (
    CLIENT_STATE_GLOBAL,
    CLIENT_STATE_INACTIVE,
    CLIENT_STATE_LOGIN,
    CLIENT_STATE_MAIN_MENU,
    CLIENT_STATE_LOBBY,
    CLIENT_STATE_GAME,
)
from Server.Const.Settings import GAME_STATE_ACTIVE, GAME_STATE_INACTIVE

CLIENT_STATE_MESSAGE = {
    CLIENT_STATE_INACTIVE: "Inactive",
    CLIENT_STATE_LOGIN: "Initalize User",
    CLIENT_STATE_MAIN_MENU: "Main Menu",
    CLIENT_STATE_LOBBY: "In Lobby",
    CLIENT_STATE_GAME: "In Game",
    CLIENT_STATE_GLOBAL: "Global",
}

GAME_STATE_MESSAGE = {
    GAME_STATE_ACTIVE: "Game active",
    GAME_STATE_INACTIVE: "Game inactive"
}

GAME_ROLE_MSG = {
    GAME_ROLE_HOST: "Host",
    GAME_ROLE_GUESSER: "Guesser"
}

