"""Много партий подряд: скорость, победы и проверка баланса денег.

Запуск: python scripts/benchmark.py --games 2000
"""

import argparse
import time
from collections import Counter

from monopoly.engine import Game
from monopoly.players import GreedyPlayer, RandomPlayer
from monopoly.state import START_MONEY

MATCHES = {
    "greedy, random": lambda seed: [GreedyPlayer(), RandomPlayer(seed)],
    "greedy, greedy": lambda seed: [GreedyPlayer(), GreedyPlayer()],
    "greedy x4": lambda seed: [GreedyPlayer() for _ in range(4)],
}

parser = argparse.ArgumentParser(description="Замерить скорость движка")
parser.add_argument("--games", type=int, default=2000, help="партий на каждую пару")
args = parser.parse_args()

for name, make_players in MATCHES.items():
    winners, reasons, rounds = Counter(), Counter(), 0
    start = time.perf_counter()
    for seed in range(args.games):
        players = make_players(seed)
        game = Game(players, seed=seed)
        result = game.play()
        winners[result.winner] += 1
        reasons[result.reason] += 1
        rounds += result.rounds
        if game.state.total_money() != START_MONEY * len(players):
            raise RuntimeError(f"Баланс денег нарушен, seed={seed}")
    seconds = time.perf_counter() - start

    print(f"{name}: {args.games / seconds:.0f} партий/с")
    print(f"  победы по местам: {dict(winners.most_common())}")
    print(f"  окончание: {dict(reasons)}, кругов в среднем: {rounds / args.games:.0f}")
