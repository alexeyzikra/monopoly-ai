"""Проверяем нумерацию действий: на неё позже будет опираться нейросеть."""

from monopoly import actions
from monopoly.actions import ACTIONS, BUILD, MORTGAGE, NUM_ACTIONS, SELL, UNMORTGAGE
from monopoly.board import PROPERTIES, STREETS


def test_action_numbers_are_fixed():
    # Если эти числа изменятся, уже обученные нейросети станут бесполезны.
    assert NUM_ACTIONS == 104
    assert (actions.END, actions.BUY, actions.PAY_JAIL, actions.ROLL) == (0, 1, 2, 3)
    assert (BUILD[1], BUILD[39]) == (4, 25)
    assert (SELL[1], SELL[39]) == (26, 47)
    assert (MORTGAGE[1], MORTGAGE[39]) == (48, 75)
    assert (UNMORTGAGE[1], UNMORTGAGE[39]) == (76, 103)


def test_common_actions_match_the_table():
    assert ACTIONS[actions.END] == ("end", None)
    assert ACTIONS[actions.BUY] == ("buy", None)
    assert ACTIONS[actions.PAY_JAIL] == ("pay_jail", None)
    assert ACTIONS[actions.ROLL] == ("roll", None)


def test_number_converts_back_to_kind_and_position():
    for kind, table, positions in (
        ("build", BUILD, STREETS),
        ("sell", SELL, STREETS),
        ("mortgage", MORTGAGE, PROPERTIES),
        ("unmortgage", UNMORTGAGE, PROPERTIES),
    ):
        assert tuple(table) == positions
        for position, action in table.items():
            assert ACTIONS[action] == (kind, position)


def test_action_name():
    assert actions.action_name(actions.BUY) == "buy"
    assert actions.action_name(BUILD[39]) == "build Boardwalk"
