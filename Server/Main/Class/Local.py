from random import shuffle


class ActivePlayers:
    class _ActivePlayerList:
        def __init__(self):
            self._players = []

        def get_head(self):
            return self._players[0] if self._players else None

        def contains(self, player):
            return player in self._players

        def to_list(self):
            return self._players.copy()

        def delete_node(self, player):
            if player in self._players:
                self._players.remove(player)

        def empty(self):
            return not self._players

        def shift(self):
            if self._players:
                self._players.append(self._players.pop(0))

        def from_list(self, players):
            self._players = list(players)

        def randomize(self):
            shuffle(self._players)
