import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import database.game_guesses as game_guesses
import database.game_players as game_players
import database.games as games
import database.users as users
from database.models import Base, Game as DatabaseGame, GameGuess, GamePlayer, Lobby
from Server.Const.Server import GAME_MODE_VS, GAME_STATE_PRE
import Server.DatabaseServerice as database_service
from Server.Main.Class.Game import Game, GameSettings
from Server.Main.Class.Player import Player
from Server.Util.Helper import GameHelper
from Server.Util import LeaveUtil
from Server.Const.Const import CLIENT_STATE_LOBBY


class TestClient:
    def __init__(self, username):
        self.username = username
        self.client_id = username
        self.state = CLIENT_STATE_LOBBY

    def get_username(self):
        return self.username

    def get_id(self):
        return self.client_id

    def get_curr_state(self):
        return self.state

    def set_curr_state(self, state):
        self.state = state

    def send_response(self, response):
        pass


class DatabaseServiceIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            expire_on_commit=False,
        )
        self.addCleanup(self.engine.dispose)

        for module in (game_guesses, game_players, games, users):
            session_patch = patch.object(
                module,
                "SessionLocal",
                self.session_factory,
            )
            session_patch.start()
            self.addCleanup(session_patch.stop)

        flag_patch = patch.object(database_service, "SERVER_ENABLE_DATABASE", True)
        flag_patch.start()
        self.addCleanup(flag_patch.stop)

    def test_persists_game_lifecycle(self):
        self.assertNotIn("Winners", Base.metadata.tables)
        self.assertNotIn("winner_id", DatabaseGame.__table__.columns)

        host_client = TestClient("service-host")
        settings = GameSettings.game_settings_factory(
            GAME_MODE_VS,
            maxPlayer=4,
        )
        game = Game.game_factory(
            host_client,
            "SERVICE-TEST",
            GAME_MODE_VS,
            settings=settings,
        )
        database_service.Services.Game.save(game)
        host = game.get_host_safe()

        database_game = games.get_game_by_lobby_code("SERVICE-TEST")
        host_user = database_service.Services.Users.save("service-host")
        self.assertEqual(database_game.host_id, host_user.user_id)
        self.assertEqual(database_game.lobby_id, 0)
        self.assertTrue(game._database_enabled)
        self.assertEqual(
            database_service.Services.Users.save("service-host").user_id,
            host_user.user_id,
        )
        next_game = games.create_game(
            host_id=host_user.user_id,
            lobby_code="SERVICE-TEST-NEXT",
        )
        self.assertEqual(next_game.lobby_id, 1)

        host_participation = database_service.Services.Players.save(game, host)
        self.assertEqual(host_participation.role, "Host")

        guesser = Player.player_factory(TestClient("service-guesser"))
        game.get_players_safe().append(guesser)
        guesser_user = database_service.Services.Users.save("service-guesser")

        loser = Player.player_factory(TestClient("service-loser"))
        loser_user = database_service.Services.Users.save("service-loser")
        loser_participation = database_service.Services.Players.save(game, loser)
        self.assertEqual(loser_participation.user_id, loser_user.user_id)

        game.set_secret_word_safe("cat")
        started_game = database_service.Services.Game.start(game)
        self.assertEqual(started_game.status, "InProgress")
        guesser_participation = database_service.Services.Players.save(
            game,
            guesser,
        )
        self.assertEqual(guesser_participation.user_id, guesser_user.user_id)
        self.assertEqual(guesser_participation.role, "Guesser")

        database_service.Services.Game.set_secret_word(game, "cat")

        database_service.Services.Guess.save(
            game,
            guesser,
            {"Letter": "c", "Pos": [1]},
        )
        database_service.Services.Guess.save(
            game,
            host,
            {"Letter": "c", "Pos": [1]},
        )
        database_service.Services.Guess.save(
            game,
            guesser,
            {"Letter": "z", "Pos": []},
        )

        finished_game = database_service.Services.Game.finish(
            game,
            [host, guesser],
        )
        self.assertEqual(finished_game.status, "Completed")

        with self.session_factory() as session:
            stored_game = session.scalar(
                select(DatabaseGame).where(
                    DatabaseGame.lobby_code == "SERVICE-TEST"
                )
            )
            self.assertEqual(stored_game.secret_word, "cat")
            self.assertIsNotNone(stored_game.started_at)

            stored_players = list(
                session.scalars(
                    select(GamePlayer).where(GamePlayer.game_id == stored_game.game_id)
                ).all()
            )
            self.assertEqual(len(stored_players), 3)
            self.assertEqual(
                {player.user_id: player.result for player in stored_players},
                {
                    host_user.user_id: "Won",
                    guesser_user.user_id: "Won",
                    loser_user.user_id: "Lost",
                },
            )

            stored_guesses = list(
                session.scalars(
                    select(GameGuess).where(GameGuess.game_id == stored_game.game_id)
                ).all()
            )
            self.assertEqual(len(stored_guesses), 3)
            self.assertEqual(
                sum(guess.letter == "C" for guess in stored_guesses),
                2,
            )
            self.assertEqual(
                sum(not guess.is_correct for guess in stored_guesses),
                1,
            )

        next_round = Game.new_copy(game)
        next_started_game = database_service.Services.Game.start(next_round)
        self.assertNotEqual(next_started_game.game_id, database_game.game_id)
        self.assertEqual(next_started_game.lobby_id, database_game.lobby_id)

        with self.session_factory() as session:
            stored_rounds = list(
                session.scalars(
                    select(DatabaseGame)
                    .where(DatabaseGame.lobby_id == database_game.lobby_id)
                    .order_by(DatabaseGame.game_id)
                ).all()
            )
            self.assertEqual(len(stored_rounds), 2)
            self.assertEqual(stored_rounds[0].status, "Completed")
            self.assertEqual(stored_rounds[1].status, "InProgress")

        interrupted_game = database_service.Services.Game.interrupt(next_round)
        self.assertEqual(interrupted_game.status, "incomplete")
        finished_interrupted_game = database_service.Services.Game.finish(
            next_round,
            [],
        )
        self.assertEqual(finished_interrupted_game.status, "incomplete")

        ended_lobby = database_service.Services.Lobby.end(next_round)
        self.assertEqual(ended_lobby.status, "Ended")
        self.assertIsNotNone(ended_lobby.ended_at)

        with self.session_factory() as session:
            stored_lobby = session.get(Lobby, database_game.lobby_id)
            self.assertEqual(stored_lobby.status, "Ended")
            stored_round = session.get(DatabaseGame, next_started_game.game_id)
            self.assertEqual(stored_round.status, "incomplete")

    def test_leaving_full_lobby_allows_and_persists_replacement_join(self):
        host_client = TestClient("lobby-host")
        settings = GameSettings.game_settings_factory(
            GAME_MODE_VS,
            maxPlayer=2,
        )
        game = Game.game_factory(
            host_client,
            "FULL-LOBBY",
            GAME_MODE_VS,
            settings=settings,
        )
        database_service.Services.Game.save(game)

        leaving_client = TestClient("leaving-player")
        self.assertTrue(GameHelper.try_add_player_from_client(game, leaving_client))
        leaving_player = GameHelper.player_from_client(game, leaving_client)
        database_service.Services.Players.save(game, leaving_player)
        self.assertEqual(len(game.get_players_safe()), 2)

        LeaveUtil.client_leave(leaving_client, game)

        with self.session_factory() as session:
            stored_game = session.scalar(
                select(DatabaseGame).where(DatabaseGame.lobby_code == "FULL-LOBBY")
            )
            participations = list(
                session.scalars(
                    select(GamePlayer).where(GamePlayer.game_id == stored_game.game_id)
                ).all()
            )
            self.assertEqual(
                {participation.user.username for participation in participations},
                {"lobby-host"},
            )

        replacement_client = TestClient("replacement-player")
        self.assertTrue(
            GameHelper.try_add_player_from_client(game, replacement_client)
        )
        replacement_player = GameHelper.player_from_client(game, replacement_client)
        database_service.Services.Players.save(game, replacement_player)

        with self.session_factory() as session:
            stored_game = session.scalar(
                select(DatabaseGame).where(DatabaseGame.lobby_code == "FULL-LOBBY")
            )
            participations = list(
                session.scalars(
                    select(GamePlayer).where(GamePlayer.game_id == stored_game.game_id)
                ).all()
            )
            self.assertEqual(len(participations), 2)
            self.assertEqual(
                {participation.user.username for participation in participations},
                {"lobby-host", "replacement-player"},
            )
