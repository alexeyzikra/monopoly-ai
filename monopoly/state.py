"""Состояние одной партии: всё, что меняется по ходу игры.

Здесь только данные. Меняет их движок (engine.py),
а игроки получают состояние в decide() и должны только читать его.
"""

from dataclasses import dataclass

from monopoly.board import BOARD_SIZE

START_MONEY = 1500
TOTAL_HOUSES = 32
TOTAL_HOTELS = 12
HOTEL = 5  # отель хранится как «пятый дом»

# Банк вместо номера игрока. Именно None, а не -1: players[-1] в Python
# молча вернёт последнего игрока, а players[None] сразу вызовет ошибку.
BANK = None

# Фазы: какое решение движок сейчас ждёт от игрока.
PHASE_JAIL = 0     # как выходить из тюрьмы (при нехватке денег ещё продажа и залог)
PHASE_BUY = 1      # покупать ли клетку (при нехватке денег ещё продажа и залог)
PHASE_MANAGE = 2   # стройка, продажа, залог, выкуп
PHASE_DEBT = 3     # что продать или заложить, чтобы отдать долг


@dataclass(slots=True)
class PlayerState:
    """Положение одного игрока. Решения принимает не он, а класс Player."""

    index: int
    money: int = START_MONEY
    position: int = 0
    in_jail: bool = False
    jail_attempts: int = 0   # сколько раз не удалось выбросить дубль в тюрьме
    bankrupt: bool = False


class GameState:
    """Полное состояние партии."""

    __slots__ = (
        "players", "current_player", "phase", "round",
        "owner", "houses", "mortgaged",
        "houses_left", "hotels_left",
        "bank_money", "debt", "creditor",
    )

    def __init__(self, num_players):
        if not 2 <= num_players <= 4:
            raise ValueError("В игре должно быть от 2 до 4 игроков")

        self.players = [PlayerState(i) for i in range(num_players)]
        self.current_player = 0      # номер игрока, который сейчас решает
        self.phase = PHASE_MANAGE
        self.round = 0               # сколько полных кругов уже сыграно

        # Три списка по 40 элементов, индекс — номер клетки.
        self.owner = [BANK] * BOARD_SIZE       # номер владельца или BANK
        self.houses = [0] * BOARD_SIZE         # 0-4 дома, 5 — отель
        self.mortgaged = [False] * BOARD_SIZE

        # Сколько построек осталось в банке.
        self.houses_left = TOTAL_HOUSES
        self.hotels_left = TOTAL_HOTELS

        # Счёт банка начинается с нуля и может быть отрицательным:
        # банк в Монополии не разоряется, нам важен только баланс.
        self.bank_money = 0

        # Долг текущего игрока. Используется только в фазе PHASE_DEBT.
        self.debt = 0
        self.creditor = BANK         # кому должны: номер игрока или BANK

    @property
    def player(self):
        """PlayerState игрока, который сейчас принимает решение."""
        return self.players[self.current_player]

    def total_money(self):
        """Деньги игроков и банка вместе. За партию не должны меняться."""
        return self.bank_money + sum(p.money for p in self.players)
