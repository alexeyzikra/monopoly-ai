"""Игроки: принимают решения, но сами ничего в партии не меняют."""

import random

from monopoly.actions import ACTIONS, BUY, END, PAY_JAIL, ROLL
from monopoly.state import PHASE_BUY, PHASE_JAIL


class Player:
    """Базовый класс. Чтобы создать нового игрока, переопредели decide()."""

    def decide(self, state, legal_actions):
        """Выбрать одно действие из списка legal_actions.

        state -- GameState, его можно только читать.
        Кто сейчас решает: state.current_player, что решает: state.phase.
        """
        raise NotImplementedError


class RandomPlayer(Player):
    """Выбирает любое разрешённое действие наугад."""

    def __init__(self, seed=None):
        # Свой генератор, чтобы решения бота не влияли на кубики. Приставка
        # нужна, чтобы при одинаковом seed у бота и у партии решения
        # не повторяли те же случайные числа, что и броски.
        self.rng = random.Random(None if seed is None else f"bot {seed}")

    def decide(self, state, legal_actions):
        return self.rng.choice(legal_actions)


class GreedyPlayer(Player):
    """Покупает, строит и выкупает всё, что может, начиная с дорогих клеток.

    Платит только наличными: ради покупки или выхода из тюрьмы
    ничего не продаёт и не закладывает.
    """

    def decide(self, state, legal_actions):
        if BUY in legal_actions:
            return BUY
        if PAY_JAIL in legal_actions:
            return PAY_JAIL  # быстрее выйти, чтобы покупать дальше
        if state.phase == PHASE_JAIL:
            return ROLL      # наличных на штраф нет
        if state.phase == PHASE_BUY:
            return END       # наличных на покупку нет
        # Действия с клетками идут по порядку поля, самые дорогие -- в конце.
        for action in reversed(legal_actions):
            if ACTIONS[action][0] in ("build", "unmortgage"):
                return action
        if END in legal_actions:
            return END
        return legal_actions[0]  # долг: избавляемся от самой дешёвой клетки
