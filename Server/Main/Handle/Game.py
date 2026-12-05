import Server.Util.Helper.GameHelper    as GameHelper
import Server.Util.Helper.ClientHelper  as ClientHelper
import Server.Util.Helper.PlayerHelper  as PlayerHelper

from Server.DatabaseServerice import Services as  db

from Server.Const.Server  import *
from Server.Const.Shared  import *

from Server.Log.Logger   import log
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > SHARED GAME HANDLE FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def response_body_game_over_client(
        word=None, guessCount=None, life=None,
        won=None, letterValid=None, wordGuessed=None, 
        gameOver=None, guesses=None,
):
    """format game over response body for client"""
    return {
        "Message": None,
        "Word": word,
        "GuessCount": guessCount,
        "Life": life,
        "Won": won,
        "LetterValid": letterValid,
        "WordGuessed": wordGuessed,
        "GameOver": gameOver,
        "Guesses": guesses
    }

def game_over(client, game, body, soloGame=False):
    """format and send game over response to all players in game"""
    msg = "game over"
    b_code = CAST_GAME_OVER
    ap_info = []
    c_id = str(ClientHelper.id(client)) if (client is not None) else None
    s_word = GameHelper.secret_word(game)

    body["Players"] = []

    # save minimum guess count and player info for all players in game
    if soloGame:
        player = GameHelper.player_from_client(game, client)
        g_list = PlayerHelper.guess_list(player)
        minGuess = len(g_list)
        ap_info = None
        winning_players = [player] if PlayerHelper.is_winner(player) else []
    else:
        minGuess, ap_info = _format_game_over_player_info(game)
        winner_names = {
            player_info["Name"]
            for player_info in ap_info
            if player_info["Winner"]
        }
        winning_players = [
            player
            for player in GameHelper.players(game)
            if PlayerHelper.name(player) in winner_names
        ]

    db.Game.finish(game, winning_players)
    from Server.Main.Class.Game import Game as Game
    import Server.Shared.Games as Games
    Games.update_game(game, Game.new_copy(game))
    if soloGame:
        _send_game_over_response(player, body, ap_info, minGuess, s_word, c_id, b_code)
    else:
        # loop through all players in the game and send their game-over response
        for player in GameHelper.players(game):
            _send_game_over_response(player, body, ap_info, minGuess, s_word, c_id, b_code)
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME REQUEST RESPONSE HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _invalid_word_response_handle(client):
    """handle invalid game word response"""
    log("invalid game word received from client", LOG_WARN)
    ClientHelper.send_err(client, RES_ERR_INVALID_WORD)
    return client

def _invalid_guess_response_handle(client):
    """handle invalid player guess response"""
    log("invalid guess received from client", LOG_WARN)
    ClientHelper.send_err(client, RES_ERR_GUESS_INVALID)
    return client

def _send_game_over_response(player, body, ap_info, minGuess, s_word, c_id, b_code):
    """send game over response to player client"""
    # save player info
    p_client = PlayerHelper.client(player)
    p_id = str(ClientHelper.id(p_client))

    # create new player list for body
    if ap_info is None:
        n_players, g_count = [], minGuess
        b_won = PlayerHelper.is_winner(player)
    else:
        n_players, g_count = _format_game_over_response_player_info(ap_info, p_id)
        b_won = next(
            (p_info["Winner"] for p_info in ap_info if p_info["Id"] == p_id),
            False,
        )

    log(f"current player ({p_id}) guess count: {g_count}")

    # update current player info in body
    guesses = PlayerHelper.guess_list(player)
    p_life = PlayerHelper.life(player)

    body["Guesses"] = _parse_guessed_letters(guesses)
    body["GuessCount"] = g_count
    body["Word"] = s_word
    body["Players"] = n_players
    body["Life"] = p_life
    body["Won"] = b_won


    # if player is requesting client then send 2xx OK response
    # else send broadcast (3xx) response code
    if c_id is None:
        code = b_code
    else:
        code = RESP_OK_GAME_ACTION if (p_id == c_id) else b_code

    # send response to player
    msg = "game over"
    ClientHelper.send(p_client, code, body, msg)


def _send_guess(l_valid, w_guessed, g_over, hint, guesses, game, client):
    """format and send player guess response to all players in game"""

    # get player from game and save player life and guesses
    player = GameHelper.player_from_client(game, client)
    life = PlayerHelper.life(player)
    guesses = _parse_guessed_letters(guesses)

    # format client and broadcast response body
    c_bod = response_body_game_over_client(
        word=hint,        guessCount=len(guesses), life=life, 
        won=False,        letterValid=l_valid,     wordGuessed=w_guessed,   
        gameOver=g_over,  guesses=guesses
    )

    b_bod = {
        "GameOver": g_over,
        "Guesser": {
            "Name": PlayerHelper.get_name(player),
            "Life":life,
            "GuessCount": len(guesses),
            "LetterValid": l_valid,
            "WordGuessed": w_guessed
        }
    }

    # set response messsage and broadcast code based on if game is over or not
    c_bod["Message"] = "player guess"
    soloGame = len(GameHelper.players(game)) == 1
    if g_over:
        game_over(client, game, c_bod, soloGame)
    else:
        # send player guess response to requesting client and broadcast to all other players in game
        b_code = CAST_GUESSER_GUESS
        msg = "player guess"
        ClientHelper.send(client, RESP_OK_GAME_ACTION, c_bod, msg)
        if not soloGame:
            GameHelper.player_broadcast(game, b_code, b_bod, msg, [client])

def _guess_letter(client, game, player, r_body):
    """handle player guess letter request"""
    log("active player attempting to guess letter")

    # save guess from request body and get secret word for game
    guess = r_body["Guess"]
    word = GameHelper.secret_word(game)

    # verify secret word is valid
    if not _word_valid(word):
        return _invalid_word_response_handle(client)

    log(f"player guess: {guess}")

    # verify guess is valid and handle response accordingly
    guessValid = GameHelper.validate_guess(guess)
    if guessValid:
        return _valid_guess_handle(client, game, player, guess, word)
    else:
       return _invalid_guess_response_handle(client)
    
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME REQUEST HELPER FUNCTIONS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

def _format_game_over_response_player_info(ap_info, p_id):
    """format player info for specific player response. add all players to response except requesting player"""
    n_players = []
    g_count = None
    # add all players except current player
    for p_info in ap_info:
        # skip current player
        if p_info["Id"] == p_id:
            log(f"skipping player ({p_id})")
            g_count = p_info["GuessCount"]
            continue

        # copy player info and remove id
        n_info = p_info.copy()
        n_info.pop("Id")

        # add copied player info to player list
        n_players.append(n_info)

    # return player list and current player guess count
    return n_players, g_count

def _format_game_over_player_info(game):
    ap_info = []
    min_guess = -1
    players = GameHelper.players(game)
    for p in players:
        guesses = []

        # add all letters guessed by player to guesses list
        p_guess = PlayerHelper.guess_list(p)
        guesses = _parse_guessed_letters(p_guess)

        # save player guess count and role
        g_count = len(guesses)
        is_winner  = PlayerHelper.is_winner(p)
        role = PlayerHelper.role(p)

        # check if player has lowest guess count so far
        if min_guess == -1 or min_guess > g_count:
            min_guess = g_count

        # save client info of player for response body
        p_client = PlayerHelper.client(p)
        p_id = str(ClientHelper.id(p_client))

        # set player info for response body
        p_info = {
            "Name": PlayerHelper.name(p),
            "GuessCount": g_count,
            "Life": PlayerHelper.life(p),
            "Guesses": guesses,
            "Winner": is_winner,
            "Role": role["Name"],
            "Id": p_id
        }
        ap_info.append(p_info)

    if GameHelper.mode(game)["Code"] == GAME_MODE_VS:
        successful_guessers = [
            p for p in players
            if (
                PlayerHelper.role(p)["Code"] == GAME_ROLE_GUESSER
                and PlayerHelper.is_winner(p)
            )
        ]
        if successful_guessers:
            min_guess = min(
                len(PlayerHelper.guess_list(p)) for p in successful_guessers
            )
            winner_ids = {
                str(ClientHelper.id(PlayerHelper.client(p)))
                for p in successful_guessers
                if len(PlayerHelper.guess_list(p)) == min_guess
            }
        else:
            winner_ids = {
                str(ClientHelper.id(PlayerHelper.client(p)))
                for p in players
                if PlayerHelper.role(p)["Code"] == GAME_ROLE_HOST
            }
        for p_info in ap_info:
            p_info["Winner"] = p_info["Id"] in winner_ids
    else:
        for p_info in ap_info:
            p_info["Winner"] = (
                p_info["GuessCount"] == min_guess and p_info["Life"] > 0
            )

    return min_guess, ap_info

def _parse_guessed_letters(guesses):
    n_guess = []
    for g in guesses:
        n_guess.append(g["Letter"])
    return n_guess

def _valid_guess_handle(client, game, player, guess, word):
    """handle valid player guess"""
    # save guess as lowercase and get player guesses
    guess = guess.lower()
    guesses = _parse_guessed_letters(PlayerHelper.get_guess_list(player))

    # create guess info dict
    guessInfo = {"Letter": guess,"Pos": []}

    # verify guess is unique
    if guess in guesses:
        log("player has already guessed letter", LOG_WARN)
        msg = "player has already guessed letter"
        ClientHelper.send_err(client, RES_ERR_GUESS_INVALID, msg=msg)
        return client

    # save guessed letter position in secret word
    guessInfo["Pos"] = GameHelper.get_guess_pos(guess, word)
    guessInfo["Letter"] = guess

    db.Guess.save(game, player, guessInfo)

    # add guess to player guess history
    PlayerHelper.add_guess(player, guessInfo)

    # get updated player guess list and secret word hint
    guesses = PlayerHelper.get_guess_list(player)
    hint = GameHelper.get_secret_word_hint(word, guesses)
    
    # check if player guessed word
    wordGuessed = hint == word

    log("player guess validated")

    # shift active player 
    GameHelper.shift_active_players(game)

    # check if guessed letter is in secret word
    letterValid = GameHelper.letter_in_word(guess, word)
    gameOver = False

    log(f"secret word: {word} , word hint: {hint}, word guessed: {wordGuessed}")
    if letterValid:
        # if guess was correct, check if player guessed the word
        log("player guess correct")
        if wordGuessed:
            log("player guessed word")
            # if word is guesseed remove player from active players
            GameHelper.remove_active_player(game, player)
            PlayerHelper.set_winner(player, True)
    else:
        # if guess is invalid, decrease player life
        log(f"player guess incorrect")
        life = PlayerHelper.decrease_life(player)
        # check if player has remaining life and remove from active players if not
        if life <= 0:
            GameHelper.remove_active_player(game, player)
        log(f"player life remaining: {life}")

    # check if any player is still guessing 
    gameOver = not GameHelper.any_player_active(game)

    # send player guess response to all players in game
    _send_guess(letterValid, wordGuessed, gameOver, hint, guesses, game, client)

    # if game is over, reset the game
    if gameOver:
        GameHelper.reset(game)

    return client

def _word_valid(word):
    """check if word is valid"""
    return word != None and len(word.strip()) > 0

def _set_word(client, game, player, r_body):
    """handle selector setting word for game"""

    # save word from request body and validate it
    word = r_body["Word"]
    if isinstance(word, str):
        word = word.lower()
    validWord, msg = GameHelper.validate_word(game, word)
    if validWord:
        db.Game.set_secret_word(game, word)

        # update game state
        GameHelper.update_game_state(game, GAME_STATE_GUESSER)

        # update active players
        players = GameHelper.players(game)
        
        GameHelper.set_active_players(game, players)
        GameHelper.randomize_active_players(game)
        
        # remove selector from active players
        GameHelper.remove_active_player(game, player)

        # save and set word and hint for game
        wordLen = len(word)
        hint = GameHelper.get_secret_word_hint(word)
        GameHelper.set_secret_word(game, word)

        # save player info for response body
        p_info = []
        for a_player in players:
            # check if player is active player
            p_info.append({
                "Name":    PlayerHelper.name(a_player),
                "Active":  GameHelper.is_player_active(game, player)
            })

        # format response body for client
        c_body = {
            "Word": {
                "Valid": True,
                "Length": wordLen,
                "Hint": hint,
                "Secret": word
            }
        }

        # format response body for broadcast to all players in game except selector
        b_body = {
            "Word": {
                "Size": wordLen,
                "Hint": hint
            },
            "Players": p_info
        }

        # send response to selector and broadcast to all other players in game
        ClientHelper.send(client, RESP_OK_GAME_ACTION, c_body)
        GameHelper.player_broadcast(game, CAST_WORD_SELECTED, b_body, None, [client])
    else:
        ClientHelper.send_err(client, RES_ERR_INVALID_WORD, body={"Reason":msg})
    return client

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME REQUEST ACTION HANDLER
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def _query_game_info(client, game, g_state):
    """handle client game info query request"""
    players = GameHelper.players(game)
    playerInfo = []
    # for each player save their username and role
    for player in players:
        # append player name and role to player list
        playerInfo.append({
            "Player":  PlayerHelper.name(player),
            "Role":    PlayerHelper.role(player)
        })

    activePlayer = GameHelper.active_player(game)
    # if game is not currently active, return player info and game state
    if g_state == GAME_STATE_INACTIVE or g_state == GAME_STATE_PRE:
        gameInfo = {
            "Players": playerInfo,
            "State": g_state,
            "ActivePlayer": PlayerHelper.name(activePlayer) if activePlayer else None
        }
    else:
        # else if game is currently active return above info w/ current life and guesses
        life = PlayerHelper.life(activePlayer) if activePlayer else None
        if activePlayer:
            p_guess = PlayerHelper.guess_list(activePlayer)
            guesses = _parse_guessed_letters(p_guess)
        gameInfo = {
            "Players": playerInfo,
            "State": g_state,
            "Life": life,
            "Guesses": guesses,
            "ActivePlayer": PlayerHelper.name(activePlayer) if activePlayer else None
        }

    # send game info to client
    ClientHelper.send(client, RESP_OK_GAME_ACTION, gameInfo)
    return client

#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
# > GAME REQUEST HANDLERS
#~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
def game_vs(client, player, game, g_state, r_action, r_body):
    """handle client request for vs game"""
    # save player role
    p_role = PlayerHelper.role(player)["Code"]

    # verify game state and player role for that state
    if g_state == GAME_STATE_SELECTOR and p_role == GAME_ROLE_HOST:

        # verify action
        if r_action == GAME_SET_WORD:
            client = _set_word(client, game, player, r_body)
        else:
            log(f"invalid action: {r_action}", LOG_WARN)
            ClientHelper.send_err(client, RES_ERR_INVALID_ACTION)

    elif g_state == GAME_STATE_GUESSER and p_role == GAME_ROLE_GUESSER:

        # verify action
        if r_action == GAME_SET_GUESS:

            if GameHelper.is_player_active(game, player):
                _guess_letter(client, game, player, r_body)
            else:
                log(f"player is no longer active")
                ClientHelper.send_err(client, RES_ERR_PLAYER_INACTIVE)

        else:
            log(f"invalid action: {r_action}", LOG_WARN)
            ClientHelper.send_err(client, RES_ERR_INVALID_ACTION)

    else:
        log("player is not active for this game state", LOG_WARN)
        ClientHelper.send_err(client, RES_ERROR_NOT_ACTIVE_PLAYER)
    return client

def game_ai(client, game, player, r_action, r_body):
    """handle client request for dual or solo game"""

    # save game state and player obj
    g_state  = GameHelper.state(game)
    r_player = GameHelper.player_from_client(game, client)

    # verify game state
    if g_state == GAME_STATE_GUESSER:

        # verify game action
        if r_action == GAME_SET_GUESS:

            if GameHelper.is_player_active(game, r_player):
                _guess_letter(client, game, player, r_body)
            else:
                log(f"player is no longer active")
                ClientHelper.send_err(client, RES_ERR_PLAYER_INACTIVE)

        else:
            log(f"invalid game action: {r_action}", LOG_WARN)
            ClientHelper.send_err(client, RES_ERR_HEADER_ACTION)

    else:
        log(f"invalid game state: {g_state}", LOG_WARN)
        ClientHelper.send_err(client, RES_ERR_INVALID_GAME_STATE)

def handle(client, game, player, g_state, g_mode, r_body, r_action):
    """handle incoming client game request"""
    # Check if player is quering game info
    if r_action == GAME_INFO:
        log(f"game action - query game info",
             LOG_INFO)
        client = _query_game_info(client, game)
        return client
    
    # Check for game mode
    if g_mode == GAME_MODE_VS:
        log("Game mode - vs", LOG_INFO)
        return game_vs(client, player, game, g_state, r_action, r_body)
    else: 

        # verify action
        if r_action == GAME_SET_GUESS:

            # check game mode
            if g_mode == GAME_MODE_DUAL:
                log("Game mode - dual")
                game_ai(client, game, player, r_action, r_body)
            elif g_mode == GAME_MODE_SOLO:
                log("Game mode - solo")   
                game_ai(client, game, player, r_action, r_body)
            else:
                log(f"Invalid game mode ({g_mode}), expected: {GAME_MODE_DUAL}, {GAME_MODE_SOLO}", 
                LOG_WARN)
                ClientHelper.send_err(client, RES_ERR_GENERIC)

        else:
            log("Invalid game action", LOG_WARN)
            ClientHelper.send_err(client, RES_ERR_HEADER_ACTION)
            return client

    return client
        