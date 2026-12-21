"""Игроки: принимают решения, но сами ничего в партии не меняют."""

import random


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
        # Свой генератор, чтобы решения бота не влияли на кубики.
        self.rng = random.Random(seed)

    def decide(self, state, legal_actions):
        return self.rng.choice(legal_actions)
