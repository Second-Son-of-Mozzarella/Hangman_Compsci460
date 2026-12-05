#==============================
#  Settings
#============================
USERNAME_MAX_LEN = 15
USERNAME_MIN_LEN = 4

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

