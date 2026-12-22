"""Правила: отвечают на вопросы о партии, но ничего в ней не меняют."""

from monopoly.actions import (
    BUILD,
    BUY,
    END,
    MORTGAGE,
    PAY_JAIL,
    ROLL,
    SELL,
    UNMORTGAGE,
)
from monopoly.board import BOARD, GROUP_CELLS, PROPERTIES, RAILROAD, STREET
from monopoly.state import HOTEL, PHASE_BUY, PHASE_DEBT, PHASE_JAIL, PHASE_MANAGE

GO_BONUS = 200          # за проход старта или остановку на нём
JAIL_FINE = 50
MAX_JAIL_ATTEMPTS = 3   # после третьей неудачи штраф обязателен
RAILROAD_RENTS = (0, 25, 50, 100, 200)   # индекс: сколько вокзалов у владельца
UTILITY_FACTORS = (0, 4, 10)             # на что умножается сумма кубиков


def legal_actions(state):
    """Список действий, разрешённых текущему игроку в текущей фазе."""
    if state.phase == PHASE_JAIL:
        return _jail_actions(state)
    if state.phase == PHASE_BUY:
        return _buy_actions(state)
    if state.phase == PHASE_MANAGE:
        return _manage_actions(state)
    if state.phase == PHASE_DEBT:
        return _debt_actions(state)
    raise ValueError(f"Неизвестная фаза: {state.phase}")


def _jail_actions(state):
    if state.player.money >= JAIL_FINE:
        return [PAY_JAIL, ROLL]
    # Наличных мало: можно сначала продать или заложить, а потом заплатить.
    return [ROLL] + _raise_money_actions(state, JAIL_FINE)


def _buy_actions(state):
    player = state.player
    price = BOARD[player.position].price
    if player.money >= price:
        return [BUY, END]
    return [END] + _raise_money_actions(state, price)


def _raise_money_actions(state, amount):
    """Продажа и залог, чтобы набрать amount наличными.

    Если не набрать даже всем имуществом, список пустой: продавать незачем.
    Тогда у игрока остаётся один вариант, и движок не задаёт вопрос.
    Стройки и выкупа здесь нет: они только тратят деньги.
    """
    index = state.current_player
    if state.players[index].money + liquidation_value(state, index) < amount:
        return []
    return _debt_actions(state)


def _manage_actions(state):
    # Самая частая функция движка, поэтому списки берём в локальные
    # переменные, а дешёвые проверки делаем раньше дорогих.
    actions = [END]
    index = state.current_player
    money = state.player.money
    owner = state.owner
    houses = state.houses
    mortgaged = state.mortgaged
    for position in PROPERTIES:
        if owner[position] != index:
            continue
        if mortgaged[position]:
            if money >= unmortgage_cost(position):
                actions.append(UNMORTGAGE[position])
            continue
        if houses[position] == 0:
            if can_mortgage(state, position):
                actions.append(MORTGAGE[position])
        elif can_sell(state, position):
            actions.append(SELL[position])
        if can_build(state, position):
            actions.append(BUILD[position])
    return actions


def _debt_actions(state):
    """Вся продажа и весь залог, которые сейчас разрешены.

    В долгу END нет: нужно продавать или закладывать.
    """
    actions = []
    for position in PROPERTIES:
        if state.owner[position] != state.current_player:
            continue
        if can_mortgage(state, position):
            actions.append(MORTGAGE[position])
        if can_sell(state, position):
            actions.append(SELL[position])
    return actions


# ---------- Стройка и залог ----------

def can_build(state, position):
    """Может ли владелец построить здесь ещё один дом (или отель)."""
    cell = BOARD[position]
    houses = state.houses[position]
    owner = state.owner[position]
    if cell.kind != STREET or houses == HOTEL:
        return False
    if state.players[owner].money < cell.house_cost:
        return False

    # Пятая постройка -- отель, у отелей свой запас.
    in_stock = state.hotels_left if houses == HOTEL - 1 else state.houses_left
    if in_stock == 0:
        return False

    for other in GROUP_CELLS[position]:
        if state.owner[other] != owner or state.mortgaged[other]:
            return False
        if state.houses[other] < houses:
            return False  # сначала нужно достроить отстающую улицу
    return True


def can_sell(state, position):
    """Можно ли продать отсюда постройку. Продавать тоже нужно равномерно."""
    houses = state.houses[position]
    if houses == 0:
        return False
    for other in GROUP_CELLS[position]:
        if state.houses[other] > houses:
            return False
    return True


def can_mortgage(state, position):
    """Заложить можно, только если во всей группе нет построек."""
    if state.mortgaged[position]:
        return False
    houses = state.houses
    for other in GROUP_CELLS[position]:
        if houses[other]:
            return False
    return True


def mortgage_value(position):
    """Сколько банк даёт под залог: половину цены."""
    return BOARD[position].price // 2


def unmortgage_cost(position):
    """Выкуп: сумма залога плюс 10%, с округлением вверх."""
    value = mortgage_value(position)
    return value + (value + 9) // 10


def sale_price(position):
    """Сколько банк платит за один дом: половину цены постройки."""
    return BOARD[position].house_cost // 2


def liquidation_value(state, index):
    """Сколько игрок выручит, если продаст все постройки и всё заложит."""
    total = 0
    for position in PROPERTIES:
        if state.owner[position] == index and not state.mortgaged[position]:
            total += mortgage_value(position)
            total += state.houses[position] * sale_price(position)
    return total


def net_worth(state, index):
    """Капитал: деньги, клетки (заложенные за полцены) и постройки."""
    total = state.players[index].money
    for position in PROPERTIES:
        if state.owner[position] == index:
            cell = BOARD[position]
            total += cell.price // 2 if state.mortgaged[position] else cell.price
            total += state.houses[position] * cell.house_cost
    return total


# ---------- Рента ----------

def count_owned_in_group(state, position):
    """Сколько клеток из группы этой клетки принадлежит её владельцу."""
    owner = state.owner[position]
    count = 0
    for cell in GROUP_CELLS[position]:
        if state.owner[cell] == owner:
            count += 1
    return count


def rent(state, position, dice_total):
    """Рента за остановку на клетке, у которой есть владелец."""
    if state.mortgaged[position]:
        return 0

    cell = BOARD[position]
    houses = state.houses[position]
    if houses > 0:
        return cell.rents[houses]

    owned = count_owned_in_group(state, position)
    if cell.kind == STREET:
        # Монополия без домов удваивает ренту.
        has_monopoly = owned == len(GROUP_CELLS[position])
        return cell.rents[0] * 2 if has_monopoly else cell.rents[0]
    if cell.kind == RAILROAD:
        return RAILROAD_RENTS[owned]
    return UTILITY_FACTORS[owned] * dice_total
