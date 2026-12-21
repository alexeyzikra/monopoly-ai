"""Переводит состояние партии в 232 числа для входа нейросети.

Игрок, который сейчас решает, всегда на месте 0, соперники идут за ним
в порядке ходов. Поэтому сеть играет одинаково, где бы она ни сидела.

    начало  сколько  что
    0       28 x 6   клетки: владелец (4 места), дома / 5, залог
    168     4 x 4    игроки: деньги / 1500, в тюрьме, попытки / 2, банкрот
    184     40       моя позиция
    224     4        фаза
    228     4        круг / 200, дома в банке / 32, отели / 12, долг / 1500

Порядок чисел менять нельзя: веса обученных сетей привязаны к нему.
"""

import numpy as np

from monopoly.board import BOARD_SIZE, PROPERTIES
from monopoly.state import BANK, HOTEL, START_MONEY, TOTAL_HOTELS, TOTAL_HOUSES

MAX_PLAYERS = 4
NUM_PHASES = 4
CELL_SIZE = MAX_PLAYERS + 2   # владелец one-hot, дома, залог
PLAYER_SIZE = 4               # деньги, в тюрьме, попытки, банкрот

# Где начинается каждая часть массива.
PLAYERS_START = len(PROPERTIES) * CELL_SIZE
POSITION_START = PLAYERS_START + MAX_PLAYERS * PLAYER_SIZE
PHASE_START = POSITION_START + BOARD_SIZE
COMMON_START = PHASE_START + NUM_PHASES
INPUT_SIZE = COMMON_START + 4

ROUND_SCALE = 200
ATTEMPTS_SCALE = 2


def encode(state):
    """Вернуть массив float32 длины INPUT_SIZE. Состояние не меняется."""
    # Заполняем обычный список и один раз переводим его в массив:
    # запись в массив NumPy по одному числу заметно медленнее.
    x = [0.0] * INPUT_SIZE
    me = state.current_player
    num_players = len(state.players)

    start = 0
    for position in PROPERTIES:
        owner = state.owner[position]
        if owner is not BANK:  # у свободной клетки все шесть чисел равны 0
            x[start + (owner - me) % num_players] = 1.0
            x[start + MAX_PLAYERS] = state.houses[position] / HOTEL
            x[start + MAX_PLAYERS + 1] = float(state.mortgaged[position])
        start += CELL_SIZE

    for seat in range(MAX_PLAYERS):
        start = PLAYERS_START + seat * PLAYER_SIZE
        if seat < num_players:
            player = state.players[(me + seat) % num_players]
            x[start] = player.money / START_MONEY
            x[start + 1] = float(player.in_jail)
            x[start + 2] = player.jail_attempts / ATTEMPTS_SCALE
            x[start + 3] = float(player.bankrupt)
        else:
            x[start + 3] = 1.0  # пустое место выглядит как банкрот

    x[POSITION_START + state.player.position] = 1.0
    x[PHASE_START + state.phase] = 1.0

    x[COMMON_START] = state.round / ROUND_SCALE
    x[COMMON_START + 1] = state.houses_left / TOTAL_HOUSES
    x[COMMON_START + 2] = state.hotels_left / TOTAL_HOTELS
    x[COMMON_START + 3] = state.debt / START_MONEY
    return np.array(x, dtype=np.float32)
