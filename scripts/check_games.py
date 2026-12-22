"""Сыграть много партий и проверить каждую независимым судьёй.

Запуск: python scripts/check_games.py --games 100
Логи партий с нарушениями сохраняются в папку bad_logs.
"""

import argparse
import random
import sys
from collections import Counter
from pathlib import Path

from judge import Judge

from monopoly.actions import ACTIONS, BUY, END
from monopoly.engine import Game
from monopoly.players import GreedyPlayer, Player, RandomPlayer
from monopoly.state import PHASE_BUY, PHASE_MANAGE


class ChaosPlayer(Player):
    """Скупает всё, много строит и продаёт: нужен ради редких ситуаций."""

    def __init__(self, seed):
        self.rng = random.Random(f"chaos {seed}")

    def decide(self, state, legal_actions):
        if BUY in legal_actions:
            return BUY
        if state.phase == PHASE_MANAGE:
            if self.rng.random() < 0.15:
                return END
            build = [a for a in legal_actions
                     if ACTIONS[a][0] in ("build", "unmortgage")]
            if build and self.rng.random() < 0.8:
                return self.rng.choice(build)
        if state.phase == PHASE_BUY and self.rng.random() < 0.5:
            return END
        return self.rng.choice(legal_actions)


# Составы столов чередуются от партии к партии.
TABLES = ["GR", "GG", "CC", "RR", "GC", "CCC", "GCR", "CCCC", "GGGG", "GCRC"]


def make_player(letter, seed):
    if letter == "G":
        return GreedyPlayer()
    return ChaosPlayer(seed) if letter == "C" else RandomPlayer(seed)


def play(seed):
    table = TABLES[seed % len(TABLES)]
    players = [make_player(x, f"{seed}-{i}") for i, x in enumerate(table)]
    lines = []
    Game(players, seed=seed, log=lines.append).play()
    return table, lines


def main():
    parser = argparse.ArgumentParser(description="Проверить много партий")
    parser.add_argument("--games", type=int, default=100)
    parser.add_argument("--seed", type=int, default=0, help="первый seed")
    args = parser.parse_args()

    seen, dice, bad = Counter(), Counter(), 0
    for seed in range(args.seed, args.seed + args.games):
        table, lines = play(seed)
        judge = Judge(lines).run()
        seen += judge.seen
        dice += judge.dice
        if judge.errors:
            bad += 1
            folder = Path("bad_logs")
            folder.mkdir(exist_ok=True)
            (folder / f"seed_{seed}.txt").write_text(
                "\n".join(lines), encoding="utf-8")
            print(f"seed {seed}, стол {table}: нарушений {len(judge.errors)}")
            for error in judge.errors[:3]:
                print("  " + error)

    print(f"\nПартий: {args.games}, с нарушениями: {bad}")
    print("Сколько раз встретилась ситуация:")
    for name, count in sorted(seen.items()):
        print(f"  {name}: {count}")
    print("Кубики:", {side: dice[side] for side in range(1, 7)})
    sys.exit(bad > 0)


if __name__ == "__main__":
    main()
