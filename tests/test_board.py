"""Проверяем данные поля: опечатка в цене незаметно испортила бы все партии."""

from collections import Counter

import pytest

from monopoly import board
from monopoly.board import BOARD, GROUP_CELLS, PROPERTIES, RAILROADS, STREETS, UTILITIES


def test_cell_counts():
    assert len(BOARD) == 40
    assert len(STREETS) == 22
    assert len(RAILROADS) == 4
    assert len(UTILITIES) == 2
    assert len(PROPERTIES) == 28


def test_special_cells_are_in_place():
    assert BOARD[0].kind == board.GO
    assert BOARD[10].kind == board.JAIL
    assert board.JAIL_POSITION == 10
    assert BOARD[30].kind == board.GO_TO_JAIL
    assert (BOARD[4].kind, BOARD[4].tax) == (board.TAX, 200)
    assert (BOARD[38].kind, BOARD[38].tax) == (board.TAX, 100)
    assert RAILROADS == (5, 15, 25, 35)
    assert UTILITIES == (12, 28)


def test_group_sizes():
    sizes = Counter(BOARD[i].group for i in PROPERTIES)
    assert sizes == {
        "brown": 2, "light_blue": 3, "pink": 3, "orange": 3,
        "red": 3, "yellow": 3, "green": 3, "dark_blue": 2,
        "railroad": 4, "utility": 2,
    }


def test_group_cells():
    assert GROUP_CELLS[1] == (1, 3)
    assert GROUP_CELLS[39] == (37, 39)
    assert GROUP_CELLS[5] == RAILROADS
    assert GROUP_CELLS[0] == ()  # старт купить нельзя


def test_total_price():
    # Контрольная сумма: ловит опечатку в любой цене.
    assert sum(BOARD[i].price for i in PROPERTIES) == 5690


@pytest.mark.parametrize("position", STREETS)
def test_street_data(position):
    cell = BOARD[position]
    assert len(cell.rents) == 6
    # Каждый следующий дом увеличивает ренту.
    assert all(a < b for a, b in zip(cell.rents, cell.rents[1:]))
    # Дом стоит 50, 100, 150 или 200 в зависимости от стороны поля.
    assert cell.house_cost == 50 * (position // 10 + 1)


# Цена улицы и рента при 0, 1, 2, 3, 4 домах и отеле. Таблица намеренно
# повторяет board.py: опечатка в одном месте не совпадёт с другим.
STREET_DATA = {
    1: (60, (2, 10, 30, 90, 160, 250)),
    3: (60, (4, 20, 60, 180, 320, 450)),
    6: (100, (6, 30, 90, 270, 400, 550)),
    8: (100, (6, 30, 90, 270, 400, 550)),
    9: (120, (8, 40, 100, 300, 450, 600)),
    11: (140, (10, 50, 150, 450, 625, 750)),
    13: (140, (10, 50, 150, 450, 625, 750)),
    14: (160, (12, 60, 180, 500, 700, 900)),
    16: (180, (14, 70, 200, 550, 750, 950)),
    18: (180, (14, 70, 200, 550, 750, 950)),
    19: (200, (16, 80, 220, 600, 800, 1000)),
    21: (220, (18, 90, 250, 700, 875, 1050)),
    23: (220, (18, 90, 250, 700, 875, 1050)),
    24: (240, (20, 100, 300, 750, 925, 1100)),
    26: (260, (22, 110, 330, 800, 975, 1150)),
    27: (260, (22, 110, 330, 800, 975, 1150)),
    29: (280, (24, 120, 360, 850, 1025, 1200)),
    31: (300, (26, 130, 390, 900, 1100, 1275)),
    32: (300, (26, 130, 390, 900, 1100, 1275)),
    34: (320, (28, 150, 450, 1000, 1200, 1400)),
    37: (350, (35, 175, 500, 1100, 1300, 1500)),
    39: (400, (50, 200, 600, 1400, 1700, 2000)),
}


def test_all_street_prices_and_rents():
    assert {i: (BOARD[i].price, BOARD[i].rents) for i in STREETS} == STREET_DATA


def test_railroad_and_utility_prices():
    assert [BOARD[i].price for i in RAILROADS] == [200] * 4
    assert [BOARD[i].price for i in UTILITIES] == [150] * 2


def test_cell_cannot_be_changed():
    with pytest.raises(AttributeError):
        BOARD[1].price = 1
