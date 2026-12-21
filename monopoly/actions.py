"""Все действия, которые может выбрать игрок.

Действие — это целое число от 0 до NUM_ACTIONS - 1:

    0         закончить управление или отказаться от покупки
    1         купить клетку, на которой стоишь
    2         заплатить за выход из тюрьмы
    3         бросить кубики в тюрьме (выйти можно дублем)
    4 - 25    построить дом на улице (22 улицы)
    26 - 47   продать дом с улицы
    48 - 75   заложить клетку (28 клеток)
    76 - 103  выкупить клетку из залога

Номер действия никогда не меняется, поэтому позже он сможет быть
номером выхода нейросети.
"""

from monopoly.board import BOARD, PROPERTIES, STREETS

# Общие действия.
END = 0
BUY = 1
PAY_JAIL = 2
ROLL = 3

# Действия с клетками. Словарь переводит номер клетки в номер действия:
# BUILD[39] — это действие «построить дом на Boardwalk».
BUILD = {}
SELL = {}
MORTGAGE = {}
UNMORTGAGE = {}

# Обратный перевод: ACTIONS[номер] == (вид действия, номер клетки).
# У общих действий клетки нет, там None.
ACTIONS = [("end", None), ("buy", None), ("pay_jail", None), ("roll", None)]


def _number_actions(kind, table, positions):
    """Выдать действиям одного вида следующие свободные номера."""
    for position in positions:
        table[position] = len(ACTIONS)
        ACTIONS.append((kind, position))


_number_actions("build", BUILD, STREETS)
_number_actions("sell", SELL, STREETS)
_number_actions("mortgage", MORTGAGE, PROPERTIES)
_number_actions("unmortgage", UNMORTGAGE, PROPERTIES)

ACTIONS = tuple(ACTIONS)  # дальше список действий не меняется
NUM_ACTIONS = len(ACTIONS)


def action_name(action):
    """Понятное человеку название действия, например 'build Boardwalk'."""
    kind, position = ACTIONS[action]
    if position is None:
        return kind
    return f"{kind} {BOARD[position].name}"
