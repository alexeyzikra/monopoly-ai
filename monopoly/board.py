"""Игровое поле: только неизменяемые данные, без логики игры.

Клетка определяется своим номером от 0 (старт) до 39 (Boardwalk).
Кто владеет клеткой и сколько на ней домов, здесь не хранится:
это состояние конкретной партии, а поле одно на все партии.
"""

from dataclasses import dataclass

# Типы клеток. Обычные числа, потому что они сравниваются очень часто.
GO = 0
STREET = 1
RAILROAD = 2
UTILITY = 3
TAX = 4
JAIL = 5          # сама тюрьма, она же «просто посетил»
GO_TO_JAIL = 6
EMPTY = 7         # ничего не происходит: «Шанс», «Казна», бесплатная стоянка


@dataclass(frozen=True, slots=True)
class Cell:
    """Одна клетка поля. frozen=True запрещает менять её после создания."""

    name: str
    kind: int
    price: int = 0                # цена покупки
    group: str = ""               # цвет улицы, "railroad" или "utility"
    rents: tuple[int, ...] = ()   # для улиц: рента при 0, 1, 2, 3, 4 домах и отеле
    house_cost: int = 0           # цена одного дома
    tax: int = 0                  # размер налога


def _street(name, group, price, house_cost, *rents):
    return Cell(name, STREET, price=price, group=group,
                rents=rents, house_cost=house_cost)


def _railroad(name):
    return Cell(name, RAILROAD, price=200, group="railroad")


def _utility(name):
    return Cell(name, UTILITY, price=150, group="utility")


BOARD = (
    # Нижняя сторона: 0-9
    Cell("GO", GO),
    _street("Mediterranean Avenue", "brown", 60, 50, 2, 10, 30, 90, 160, 250),
    Cell("Community Chest", EMPTY),
    _street("Baltic Avenue", "brown", 60, 50, 4, 20, 60, 180, 320, 450),
    Cell("Income Tax", TAX, tax=200),
    _railroad("Reading Railroad"),
    _street("Oriental Avenue", "light_blue", 100, 50, 6, 30, 90, 270, 400, 550),
    Cell("Chance", EMPTY),
    _street("Vermont Avenue", "light_blue", 100, 50, 6, 30, 90, 270, 400, 550),
    _street("Connecticut Avenue", "light_blue", 120, 50, 8, 40, 100, 300, 450, 600),
    # Левая сторона: 10-19
    Cell("Jail", JAIL),
    _street("St. Charles Place", "pink", 140, 100, 10, 50, 150, 450, 625, 750),
    _utility("Electric Company"),
    _street("States Avenue", "pink", 140, 100, 10, 50, 150, 450, 625, 750),
    _street("Virginia Avenue", "pink", 160, 100, 12, 60, 180, 500, 700, 900),
    _railroad("Pennsylvania Railroad"),
    _street("St. James Place", "orange", 180, 100, 14, 70, 200, 550, 750, 950),
    Cell("Community Chest", EMPTY),
    _street("Tennessee Avenue", "orange", 180, 100, 14, 70, 200, 550, 750, 950),
    _street("New York Avenue", "orange", 200, 100, 16, 80, 220, 600, 800, 1000),
    # Верхняя сторона: 20-29
    Cell("Free Parking", EMPTY),
    _street("Kentucky Avenue", "red", 220, 150, 18, 90, 250, 700, 875, 1050),
    Cell("Chance", EMPTY),
    _street("Indiana Avenue", "red", 220, 150, 18, 90, 250, 700, 875, 1050),
    _street("Illinois Avenue", "red", 240, 150, 20, 100, 300, 750, 925, 1100),
    _railroad("B. & O. Railroad"),
    _street("Atlantic Avenue", "yellow", 260, 150, 22, 110, 330, 800, 975, 1150),
    _street("Ventnor Avenue", "yellow", 260, 150, 22, 110, 330, 800, 975, 1150),
    _utility("Water Works"),
    _street("Marvin Gardens", "yellow", 280, 150, 24, 120, 360, 850, 1025, 1200),
    # Правая сторона: 30-39
    Cell("Go To Jail", GO_TO_JAIL),
    _street("Pacific Avenue", "green", 300, 200, 26, 130, 390, 900, 1100, 1275),
    _street("North Carolina Avenue", "green", 300, 200, 26, 130, 390, 900, 1100, 1275),
    Cell("Community Chest", EMPTY),
    _street("Pennsylvania Avenue", "green", 320, 200, 28, 150, 450, 1000, 1200, 1400),
    _railroad("Short Line"),
    Cell("Chance", EMPTY),
    _street("Park Place", "dark_blue", 350, 200, 35, 175, 500, 1100, 1300, 1500),
    Cell("Luxury Tax", TAX, tax=100),
    _street("Boardwalk", "dark_blue", 400, 200, 50, 200, 600, 1400, 1700, 2000),
)

BOARD_SIZE = len(BOARD)
JAIL_POSITION = next(i for i, cell in enumerate(BOARD) if cell.kind == JAIL)

# Списки номеров клеток. Считаются один раз при импорте,
# чтобы не перебирать всё поле во время партии.
STREETS = tuple(i for i, cell in enumerate(BOARD) if cell.kind == STREET)
RAILROADS = tuple(i for i, cell in enumerate(BOARD) if cell.kind == RAILROAD)
UTILITIES = tuple(i for i, cell in enumerate(BOARD) if cell.kind == UTILITY)

# Всё, что можно купить, в порядке клеток на поле.
PROPERTIES = tuple(i for i, cell in enumerate(BOARD) if cell.price > 0)

# Для каждой клетки: номера всех клеток её группы, включая её саму.
# Например, GROUP_CELLS[1] == (1, 3). Для непокупаемых клеток пустой кортеж.
GROUP_CELLS = tuple(
    tuple(i for i in PROPERTIES if BOARD[i].group == cell.group)
    for cell in BOARD
)
