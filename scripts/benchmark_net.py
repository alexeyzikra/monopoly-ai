"""Скорость NetPlayer против GreedyPlayer и доля времени на encode и сеть.

Сети необученные, поэтому победы здесь ничего не говорят о качестве.

Запуск: python scripts/benchmark_net.py --games 1000
"""

import argparse
import time
from collections import Counter

from ai.encoder import encode
from ai.player import NetPlayer, best_legal, random_network
from monopoly.engine import Game
from monopoly.players import GreedyPlayer

NUM_NETWORKS = 20  # поведение случайных сетей разное, одной мало


class TimedNetPlayer(NetPlayer):
    """Решает так же, как NetPlayer, но засекает время каждой части."""

    seconds = Counter()
    decisions = 0

    def decide(self, state, legal_actions):
        t0 = time.perf_counter()
        x = encode(state)
        t1 = time.perf_counter()
        scores = self.network.forward(x)
        t2 = time.perf_counter()
        action = best_legal(scores, legal_actions)
        t3 = time.perf_counter()
        self.seconds["encode"] += t1 - t0
        self.seconds["сеть"] += t2 - t1
        self.seconds["выбор действия"] += t3 - t2
        TimedNetPlayer.decisions += 1
        return action


def play_games(player_class, networks, games):
    """Сыграть партии, вернуть (секунды, победы сети, число кругов)."""
    wins = rounds = 0
    start = time.perf_counter()
    for seed in range(games):
        # Место меняется каждую партию, сеть -- каждые две:
        # так каждая сеть играет на обоих местах.
        seat = seed % 2
        network = networks[seed // 2 % len(networks)]
        players = [GreedyPlayer()]
        players.insert(seat, player_class(network))
        result = Game(players, seed=seed).play()
        wins += result.winner == seat
        rounds += result.rounds
    return time.perf_counter() - start, wins, rounds


parser = argparse.ArgumentParser(description="Замерить скорость нейросети")
parser.add_argument("--games", type=int, default=1000)
args = parser.parse_args()

networks = [random_network(seed) for seed in range(NUM_NETWORKS)]
play_games(NetPlayer, networks, 20)  # прогрев, в замер не входит

seconds, wins, rounds = play_games(NetPlayer, networks, args.games)
print(f"NetPlayer против GreedyPlayer: {args.games / seconds:.0f} партий/с")
print(f"  кругов в среднем: {rounds / args.games:.0f}, побед сети: {wins}")

# Отдельный прогон: таймеры сами немного замедляют партию.
total, _, _ = play_games(TimedNetPlayer, networks, args.games)
decisions = TimedNetPlayer.decisions
parts = dict(TimedNetPlayer.seconds)
parts["движок и соперник"] = total - sum(parts.values())
print(f"\nРешений сети за партию: {decisions / args.games:.0f}")
for name, spent in parts.items():
    print(f"  {name:18} {spent / decisions * 1e6:6.1f} мкс на решение, "
          f"{spent / total:4.0%} времени")
