"""Общие помощники для тестов: заданные кубики и заданные решения."""

from monopoly.actions import END
from monopoly.engine import Game
from monopoly.players import Player


class ScriptedPlayer(Player):
    """Отвечает по заранее заданному списку и запоминает, что ему разрешали.

    Когда ответы кончились, отвечает END: например, отказывается от покупки.
    """

    def __init__(self, *answers):
        self.answers = list(answers)
        self.seen = []

    def decide(self, state, legal_actions):
        self.seen.append(list(legal_actions))
        return self.answers.pop(0) if self.answers else END


def make_game(*answers):
    """Партия на двоих, где игрок 0 отвечает по списку answers."""
    return Game([ScriptedPlayer(*answers), ScriptedPlayer()], seed=0)


def play_turn(game, *rolls, index=0):
    """Сыграть ход с заданными бросками, например play_turn(game, (1, 2))."""
    remaining = list(rolls)
    game._roll_dice = lambda: remaining.pop(0)
    game.play_turn(index)
    assert remaining == [], "движок бросил кубики меньше раз, чем ожидалось"
