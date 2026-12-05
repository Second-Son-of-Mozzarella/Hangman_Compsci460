from database.game_guesses import create_guess
from database.game_players import get_game_players, join_game, leave_game
from database.games import (
    create_game,
    end_lobby,
    finish_game,
    get_game_by_lobby_code,
    mark_game_incomplete,
    update_game_secret_word,
    update_game_status,
)
from database.users import create_user, get_user_by_username

from Server.Const.Settings import SERVER_ENABLE_DATABASE


def _database_game(game):
    """Find a persisted game by its server lobby code."""
    database_game = get_game_by_lobby_code(game.get_code_safe())
    if database_game is None:
        raise ValueError(f"Game {game.get_code_safe()} is not in the database.")
    return database_game


def _database_user(username):
    """Find a persisted user by username."""
    user = get_user_by_username(username)
    if user is None:
        raise ValueError(f"User {username!r} is not in the database.")
    return user


class Services:
    class Users:
        @staticmethod
        def save(username):
            """Return the existing user or create the account."""
            if not SERVER_ENABLE_DATABASE:
                return
            user = get_user_by_username(username)
            if user is not None:
                return user

            try:
                return create_user(username)
            except ValueError:
                # Another request may have created this username after the first lookup.
                user = get_user_by_username(username)
                if user is None:
                    raise
                return user

    class Players:
        @staticmethod
        def save(game, player):
            """Ensure the server player has a participation record for this game."""
            if not SERVER_ENABLE_DATABASE:
                return
            if not getattr(game, "_database_enabled", False):
                return None

            database_game = _database_game(game)
            if database_game.status == "Completed":
                database_game = Services.Game._create_round(
                    game,
                    database_game.lobby_id,
                )
            user = Services.Users.save(player.get_name_safe())

            # Game creation already adds the host, so don't insert them twice.
            for participation in get_game_players(database_game.game_id):
                if participation.user_id == user.user_id:
                    return participation

            return join_game(database_game.game_id, user.user_id)

        @staticmethod
        def leave(game, player):
            """Remove a player's participation when they leave an open lobby."""
            if not SERVER_ENABLE_DATABASE or not getattr(game, "_database_enabled", False):
                return None

            database_game = _database_game(game)
            if database_game.status != "Lobby":
                return None

            user = _database_user(player.get_name_safe())
            participation = next(
                (
                    item
                    for item in get_game_players(database_game.game_id)
                    if item.user_id == user.user_id
                ),
                None,
            )
            if participation is None:
                raise ValueError(
                    f"User {user.username!r} is not participating in "
                    f"game {database_game.lobby_code!r}."
                )

            return leave_game(participation.participation_id)

    class Guess:
        @staticmethod
        def save(game, player, guess):
            """Persist a guess against the player's game participation."""
            if not SERVER_ENABLE_DATABASE or not getattr(game, "_database_enabled", False):
                return None

            database_game = _database_game(game)
            user = _database_user(player.get_name_safe())
            # Resolve the database participation ID required by the guesses table.
            participation = next(
                (
                    item
                    for item in get_game_players(database_game.game_id)
                    if item.user_id == user.user_id
                ),
                None,
            )
            if participation is None:
                raise ValueError(
                    f"User {user.username!r} (ID {user.user_id}) is not "
                    f"participating in game {database_game.lobby_code!r} "
                    f"(ID {database_game.game_id})."
                )

            positions = guess["Pos"]
            # A non-empty position list means the guessed letter was correct.
            return create_guess(
                game_id=database_game.game_id,
                participation_id=participation.participation_id,
                letter=guess["Letter"],
                is_correct=bool(positions),
                positions=positions,
            )

    class Game:
        @staticmethod
        def _create_round(game, lobby_id=None):
            settings = game.get_settings_safe()
            player_count = settings.get_player_count()
            word_length = settings.get_word_length()
            host = Services.Users.save(game.get_host_safe().get_name_safe())

            return create_game(
                host_id=host.user_id,
                lobby_code=game.get_code_safe(),
                visibility=settings.get_is_visible(),
                max_players=player_count["Max"],
                starting_lives=settings.get_guesser_life(),
                min_word_length=word_length["Min"],
                max_word_length=word_length["Max"],
                lobby_id=lobby_id,
            )

        @staticmethod
        def save(game):
            """Create a lobby and its first game record."""
            if not SERVER_ENABLE_DATABASE:
                return None

            database_game = Services.Game._create_round(game)
            game._database_enabled = True
            game._database_lobby_id = database_game.lobby_id
            return database_game

        @staticmethod
        def start(game):
            """Mark the persisted game active and save an already-set word."""
            if not SERVER_ENABLE_DATABASE or not getattr(game, "_database_enabled", False):
                return None

            database_game = _database_game(game)
            if database_game.status == "Completed":
                database_game = Services.Game._create_round(
                    game,
                    database_game.lobby_id,
                )

            # Ensure every in-memory player has a row before the lobby closes.
            for player in game.get_players_safe():
                Services.Players.save(game, player)

            updated_game = update_game_status(
                database_game.game_id,
                "InProgress",
            )
            if updated_game is None:
                raise ValueError("Game does not exist in the database.")

            secret_word = game.get_secret_word_safe()
            if secret_word:
                update_game_secret_word(database_game.game_id, secret_word)
            return updated_game

        @staticmethod
        def set_secret_word(game, secret_word):
            """Persist the word selected for a game."""
            if not SERVER_ENABLE_DATABASE or not getattr(game, "_database_enabled", False):
                return None

            database_game = _database_game(game)
            return update_game_secret_word(database_game.game_id, secret_word)

        @staticmethod
        def finish(game, winning_players):
            """Complete a game and save each participant's result."""
            if not SERVER_ENABLE_DATABASE or not getattr(game, "_database_enabled", False):
                return None

            database_game = _database_game(game)
            winner_ids = [
                _database_user(player.get_name_safe()).user_id
                for player in winning_players
            ]
            finished_game = finish_game(
                database_game.game_id,
                winner_ids=winner_ids,
            )
            if finished_game is None:
                raise ValueError("Game does not exist in the database.")

            return finished_game

        @staticmethod
        def interrupt(game):
            """Record an in-progress round that returns to the lobby unfinished."""
            if not SERVER_ENABLE_DATABASE or not getattr(game, "_database_enabled", False):
                return None

            database_game = _database_game(game)
            return mark_game_incomplete(database_game.game_id)

    class Lobby:
        @staticmethod
        def end(game):
            """Mark the lobby ended when its server-side lobby closes."""
            if not SERVER_ENABLE_DATABASE or not getattr(game, "_database_enabled", False):
                return None

            database_game = _database_game(game)
            ended_lobby = end_lobby(database_game.lobby_id)
            if ended_lobby is None:
                raise ValueError("Lobby does not exist in the database.")
            return ended_lobby
