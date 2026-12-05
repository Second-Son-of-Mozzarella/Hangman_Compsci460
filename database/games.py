
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from database.connection import SessionLocal
from database.models import Game, GamePlayer, Lobby


# CREATE

def create_game(
    host_id: int,
    lobby_code: str,
    visibility: bool = True,
    max_players: int = 2,
    starting_lives: int = 6,
    min_word_length: int = 3,
    max_word_length: int = 15,
    lobby_id: int | None = None,
):
    """
    Create a game and its host participation record.

    Both records are committed in one transaction.
    Returns the new Game object.
    """

    with SessionLocal.begin() as session:
        if lobby_id is None:
            lobby = Lobby(lobby_code=lobby_code)
            session.add(lobby)
            session.flush()
            lobby.lobby_id -= 1
            session.flush()
            lobby_id = lobby.lobby_id
        else:
            lobby = session.get(Lobby, lobby_id)
            if lobby is None:
                raise ValueError(f"Lobby {lobby_id} does not exist.")
            if lobby.lobby_code != lobby_code:
                raise ValueError("Lobby code does not match the lobby ID.")
            if lobby.status != "Active":
                raise ValueError("Cannot create a game in an ended lobby.")

        game = Game(
            lobby_id=lobby_id,
            host_id=host_id,
            lobby_code=lobby_code,
            visibility=visibility,
            max_players=max_players,
            starting_lives=starting_lives,
            min_word_length=min_word_length,
            max_word_length=max_word_length,
            status="Lobby"
        )

        session.add(game)
        session.flush()  # Generate game_id before creating participation.

        host = GamePlayer(
            game_id=game.game_id,
            user_id=host_id,
            role="Host",
            remaining_guesses=starting_lives
        )

        session.add(host)
        session.flush()

        session.refresh(game)
        return game


# READ

def get_game(game_id: int):
    """Retrieve a game by its ID."""

    with SessionLocal() as session:
        return session.get(Game, game_id)


def get_game_by_lobby_code(lobby_code: str):
    """Retrieve the most recently created game in a lobby."""

    with SessionLocal() as session:
        statement = select(Game).where(
            Game.lobby_code == lobby_code
        ).order_by(Game.game_id.desc())
        return session.scalar(statement)


def get_games_by_lobby_id(lobby_id: int):
    """Retrieve every game session recorded for a lobby."""

    with SessionLocal() as session:
        statement = select(Game).where(
            Game.lobby_id == lobby_id
        ).order_by(Game.game_id)
        return list(session.scalars(statement).all())


def get_lobby_by_code(lobby_code: str):
    """Retrieve a lobby using its code."""

    with SessionLocal() as session:
        statement = select(Lobby).where(Lobby.lobby_code == lobby_code)
        return session.scalar(statement)


def get_all_games():
    """Retrieve all games."""

    with SessionLocal() as session:
        statement = select(Game).order_by(Game.game_id)
        return list(session.scalars(statement).all())


def get_open_lobbies():
    """Retrieve publicly visible games that are still accepting players."""

    with SessionLocal() as session:
        statement = select(Game).where(
            Game.visibility == True,
            Game.status == "Lobby"
        ).order_by(Game.created_at)

        return list(session.scalars(statement).all())


def end_lobby(lobby_id: int):
    """Mark a lobby ended and record when it closed."""

    with SessionLocal() as session:
        lobby = session.get(Lobby, lobby_id)
        if lobby is None:
            return None

        if lobby.status != "Ended":
            lobby.status = "Ended"
            lobby.ended_at = datetime.now()

            latest_game = session.scalar(
                select(Game)
                .where(Game.lobby_id == lobby_id)
                .order_by(Game.game_id.desc())
            )
            if latest_game is not None and latest_game.status == "InProgress":
                latest_game.status = "incomplete"
                latest_game.finished_at = lobby.ended_at
            elif latest_game is not None and latest_game.status == "Lobby":
                latest_game.status = "Cancelled"
                latest_game.finished_at = lobby.ended_at

            session.commit()
            session.refresh(lobby)

        return lobby


# UPDATE

def update_game_settings(
    game_id: int,
    visibility=None,
    max_players=None,
    starting_lives=None,
    min_word_length=None,
    max_word_length=None
):
    """Update lobby settings before the game starts."""

    with SessionLocal() as session:
        try:
            game = session.get(Game, game_id)

            if game is None:
                return None

            if game.status != "Lobby":
                raise ValueError("Cannot change settings after the game starts.")

            if visibility is not None:
                game.visibility = visibility

            if max_players is not None:
                game.max_players = max_players

            if starting_lives is not None:
                game.starting_lives = starting_lives

            if min_word_length is not None:
                game.min_word_length = min_word_length

            if max_word_length is not None:
                game.max_word_length = max_word_length

            session.commit()
            session.refresh(game)
            return game

        except (IntegrityError, SQLAlchemyError):
            session.rollback()
            raise


def update_game_status(game_id: int, new_status: str):
    """Change the status of a game."""
    allowed_statuses = {
        "Lobby", "InProgress", "Completed", "Cancelled", "incomplete"
    }

    if new_status not in allowed_statuses:
        raise ValueError("Invalid game status.")

    with SessionLocal() as session:
        game = session.get(Game, game_id)

        if game is None:
            return None

        game.status = new_status
        if new_status == "InProgress" and game.started_at is None:
            game.started_at = datetime.now()
        session.commit()
        session.refresh(game)

        return game


def mark_game_incomplete(game_id: int):
    """Mark a started game incomplete when its round is interrupted."""

    with SessionLocal() as session:
        game = session.get(Game, game_id)
        if game is None:
            return None

        if game.status == "InProgress":
            game.status = "incomplete"
            game.finished_at = datetime.now()
            session.commit()
            session.refresh(game)

        return game


def update_game_secret_word(game_id: int, secret_word: str):
    """Save the secret word for an existing game."""

    with SessionLocal() as session:
        game = session.get(Game, game_id)

        if game is None:
            return None

        game.secret_word = secret_word
        session.commit()
        session.refresh(game)

        return game


def finish_game(game_id: int, winner_ids: list[int] | None = None):
    """Complete a game and record each participant's result."""
    with SessionLocal() as session:
        game = session.get(Game, game_id)

        if game is None:
            return None

        if game.status == "incomplete":
            return game

        selected_winner_ids = set(winner_ids or [])

        players = session.scalars(
            select(GamePlayer).where(GamePlayer.game_id == game_id)
        ).all()
        participant_ids = {player.user_id for player in players}
        if not selected_winner_ids.issubset(participant_ids):
            raise ValueError("Every winner must be a participant in the game.")

        for player in players:
            player.result = (
                "Won" if player.user_id in selected_winner_ids else "Lost"
            )

        game.status = "Completed"
        game.finished_at = datetime.now()

        session.commit()
        session.refresh(game)

        return game


# DELETE

def delete_game(game_id: int):
    """Delete a game and its associated records."""

    with SessionLocal() as session:
        try:
            game = session.get(Game, game_id)

            if game is None:
                return False

            session.delete(game)
            session.commit()

            return True

        except IntegrityError:
            session.rollback()
            raise ValueError(
                "Cannot delete game: other records reference this game."
            )

        except SQLAlchemyError:
            session.rollback()
            raise
