"""Общие помощники для тестов: заданные кубики и заданные решения."""

from monopoly.actions import END
from monopoly.board import GROUP_CELLS, PROPERTIES
from monopoly.engine import Game
from monopoly.players import Player
from monopoly.state import HOTEL, TOTAL_HOTELS, TOTAL_HOUSES


class ScriptedPlayer(Player):
    """Отвечает по заранее заданному списку и запоминает, что ему разрешали.

    Когда ответы кончились, отвечает END: например, отказывается от покупки.
    """

    def __init__(self, *answers):
        self.answers = list(answers)
        self.seen = []     # списки разрешённых действий, по одному на вопрос
        self.phases = []   # в какой фазе был каждый вопрос

    def decide(self, state, legal_actions):
        self.seen.append(list(legal_actions))
        self.phases.append(state.phase)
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


def give(state, owner, *positions):
    """Сделать игрока owner владельцем перечисленных клеток."""
    for position in positions:
        state.owner[position] = owner


def check_state(state, total_money):
    """Правила, которые верны в любой момент любой партии."""
    assert state.total_money() == total_money
    assert all(p.money >= 0 for p in state.players)
    assert (state.debt, state.creditor) == (0, None)  # долги закрыты

    for player in state.players:
        if player.bankrupt:
            assert player.money == 0
            assert player.index not in state.owner

    # Дома и отели не появляются и не пропадают.
    houses = sum(h for h in state.houses if h < HOTEL)
    hotels = state.houses.count(HOTEL)
    assert state.houses_left >= 0 and state.hotels_left >= 0
    assert houses + state.houses_left == TOTAL_HOUSES
    assert hotels + state.hotels_left == TOTAL_HOTELS

    for position in PROPERTIES:
        group = GROUP_CELLS[position]
        levels = [state.houses[i] for i in group]
        assert max(levels) - min(levels) <= 1  # построено равномерно
        if max(levels) > 0:
            assert len({state.owner[i] for i in group}) == 1
            assert not any(state.mortgaged[i] for i in group)
        if state.mortgaged[position]:
            assert state.owner[position] is not None
