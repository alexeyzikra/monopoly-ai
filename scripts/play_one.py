"""Одна партия с подробным логом.

Запуск: python scripts/play_one.py --seed 42
"""

import argparse

from monopoly.engine import Game
from monopoly.players import GreedyPlayer, RandomPlayer

parser = argparse.ArgumentParser(description="Показать одну партию")
parser.add_argument("--seed", type=int, default=42)
parser.add_argument("--rounds", type=int, default=200, help="лимит кругов")
args = parser.parse_args()

players = [GreedyPlayer(), RandomPlayer(args.seed)]
Game(players, seed=args.seed, max_rounds=args.rounds, log=print).play()
