"""Проверяем начальное состояние партии."""

import pytest

from monopoly.state import BANK, GameState


@pytest.mark.parametrize("num_players", [2, 3, 4])
def test_new_game(num_players):
    state = GameState(num_players)

    assert [p.index for p in state.players] == list(range(num_players))
    for player in state.players:
        assert player.money == 1500
        assert player.position == 0
        assert not player.in_jail
        assert not player.bankrupt

    assert state.owner == [BANK] * 40
    assert state.houses == [0] * 40
    assert state.mortgaged == [False] * 40
    assert (state.houses_left, state.hotels_left) == (32, 12)
    assert state.total_money() == 1500 * num_players


@pytest.mark.parametrize("num_players", [0, 1, 5])
def test_wrong_number_of_players(num_players):
    with pytest.raises(ValueError):
        GameState(num_players)


def test_player_is_the_one_who_decides():
    state = GameState(3)
    state.current_player = 2
    assert state.player is state.players[2]


def test_games_do_not_share_data():
    first, second = GameState(2), GameState(2)
    first.owner[1] = 0
    first.players[0].money = 0
    assert second.owner[1] is BANK
    assert second.players[0].money == 1500


def test_typo_in_field_name_is_an_error():
    # Благодаря __slots__ опечатка не создаст новое поле молча.
    state = GameState(2)
    with pytest.raises(AttributeError):
        state.hous_left = 10
    with pytest.raises(AttributeError):
        state.players[0].mony = 10


def test_total_money_includes_the_bank():
    state = GameState(2)
    state.players[0].money -= 200
    state.bank_money += 200
    assert state.total_money() == 3000
