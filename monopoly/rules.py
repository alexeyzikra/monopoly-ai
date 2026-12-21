"""Правила: отвечают на вопросы о партии, но ничего в ней не меняют."""

from monopoly.actions import BUY, END, PAY_JAIL, ROLL
from monopoly.board import BOARD, GROUP_CELLS, RAILROAD, STREET
from monopoly.state import PHASE_BUY, PHASE_JAIL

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
    raise ValueError(f"Неизвестная фаза: {state.phase}")


def _jail_actions(state):
    if state.player.money >= JAIL_FINE:
        return [PAY_JAIL, ROLL]
    return [ROLL]


def _buy_actions(state):
    player = state.player
    if player.money >= BOARD[player.position].price:
        return [BUY, END]
    return [END]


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
