"""NetPlayer: выбор действия и целые партии."""

import numpy as np
import pytest

from ai.encoder import encode
from ai.network import Network
from ai.player import NetPlayer, best_legal, random_network
from monopoly.engine import Game
from monopoly.players import GreedyPlayer
from monopoly.state import GameState


def test_only_legal_actions_are_compared():
    scores = np.full(104, -5.0)
    scores[50] = 100   # лучшее, но запрещено
    scores[25] = -1    # лучшее из разрешённых, хотя и отрицательное
    assert best_legal(scores, [0, 4, 25]) == 25


def test_decide_uses_network_scores():
    net = random_network(seed=3)
    state = GameState(2)
    legal = [0, 10, 60, 90]
    scores = net.forward(encode(state))
    assert NetPlayer(net).decide(state, legal) == max(legal, key=lambda a: scores[a])


def test_wrong_network_size_is_rejected():
    with pytest.raises(ValueError):
        NetPlayer(Network.random((231, 64, 104), seed=0))


@pytest.mark.parametrize("opponents", [1, 2, 3])
def test_full_games_are_valid_and_repeatable(opponents):
    def play(seed):
        players = [GreedyPlayer() for _ in range(opponents)]
        players.insert(seed % (opponents + 1), NetPlayer(random_network(seed)))
        return Game(players, seed=seed).play()

    for seed in range(4):
        assert play(seed) == play(seed)


def test_saved_network_plays_the_same_game(tmp_path):
    net = random_network(seed=5)
    net.save(tmp_path / "net.npz")
    loaded = Network.load(tmp_path / "net.npz")
    results = [Game([NetPlayer(n), GreedyPlayer()], seed=5).play()
               for n in (net, loaded)]
    assert results[0] == results[1]
