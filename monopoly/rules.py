"""Правила: отвечают на вопросы о партии, но ничего в ней не меняют."""

from monopoly.actions import PAY_JAIL, ROLL
from monopoly.state import PHASE_JAIL

GO_BONUS = 200          # за проход старта или остановку на нём
JAIL_FINE = 50
MAX_JAIL_ATTEMPTS = 3   # после третьей неудачи штраф обязателен


def legal_actions(state):
    """Список действий, разрешённых текущему игроку в текущей фазе."""
    if state.phase == PHASE_JAIL:
        return _jail_actions(state)
    raise ValueError(f"Неизвестная фаза: {state.phase}")


def _jail_actions(state):
    if state.player.money >= JAIL_FINE:
        return [PAY_JAIL, ROLL]
    return [ROLL]
