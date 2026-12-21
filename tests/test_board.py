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


def test_known_rents():
    assert BOARD[1].rents == (2, 10, 30, 90, 160, 250)
    assert BOARD[39].rents == (50, 200, 600, 1400, 1700, 2000)


def test_cell_cannot_be_changed():
    with pytest.raises(AttributeError):
        BOARD[1].price = 1
