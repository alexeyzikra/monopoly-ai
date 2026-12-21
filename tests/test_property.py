"""Покупка клеток, аренда и жадный бот."""

import pytest
from helpers import make_game, play_turn

from monopoly.actions import BUY, END, PAY_JAIL, ROLL
from monopoly.board import BOARD, PROPERTIES
from monopoly.engine import Game
from monopoly.players import GreedyPlayer, RandomPlayer
from monopoly.rules import rent
from monopoly.state import BANK, HOTEL, GameState


def state_with_owner(*positions, owner=1):
    """Состояние, где перечисленные клетки принадлежат игроку owner."""
    state = GameState(2)
    for position in positions:
        state.owner[position] = owner
    return state


# ---------- Покупка ----------

def test_buy():
    game = make_game(BUY)
    play_turn(game, (1, 2))
    assert game.state.owner[3] == 0
    assert game.state.players[0].money == 1440
    assert game.state.bank_money == 60


def test_decline_to_buy():
    game = make_game(END)
    play_turn(game, (1, 2))
    assert game.players[0].seen == [[BUY, END]]
    assert game.state.owner[3] is BANK
    assert game.state.players[0].money == 1500


@pytest.mark.parametrize("money, asked", [(60, True), (59, False)])
def test_offer_only_if_player_has_enough_money(money, asked):
    game = make_game()
    game.state.players[0].money = money
    play_turn(game, (1, 2))
    assert bool(game.players[0].seen) == asked


def test_buy_twice_in_one_turn_after_double():
    game = make_game(BUY, BUY)
    play_turn(game, (3, 3), (1, 2))
    assert game.state.owner[6] == 0
    assert game.state.owner[9] == 0
    assert game.state.players[0].money == 1500 - 100 - 120


# ---------- Размер ренты ----------

def test_street_rent_without_monopoly():
    assert rent(state_with_owner(39), 39, 7) == 50


def test_monopoly_doubles_rent():
    assert rent(state_with_owner(37, 39), 39, 7) == 100


def test_group_split_between_players_is_not_monopoly():
    state = state_with_owner(39)
    state.owner[37] = 0
    assert rent(state, 39, 7) == 50


@pytest.mark.parametrize("houses, expected", [(1, 200), (4, 1700), (HOTEL, 2000)])
def test_rent_with_buildings(houses, expected):
    state = state_with_owner(37, 39)
    state.houses[39] = houses
    assert rent(state, 39, 7) == expected
    assert rent(state, 37, 7) == 70  # соседняя улица без домов: двойная рента


@pytest.mark.parametrize("stations, expected", [
    ((5,), 25), ((5, 15), 50), ((5, 15, 25), 100), ((5, 15, 25, 35), 200),
])
def test_railroad_rent(stations, expected):
    assert rent(state_with_owner(*stations), 5, 7) == expected


def test_utility_rent_depends_on_dice():
    assert rent(state_with_owner(12), 12, 7) == 28
    assert rent(state_with_owner(12, 28), 12, 7) == 70


def test_mortgaged_cell_gives_no_rent():
    state = state_with_owner(37, 39)
    state.mortgaged[39] = True
    assert rent(state, 39, 7) == 0
    assert rent(state, 37, 7) == 70  # владеет группой по-прежнему


# ---------- Оплата ренты ----------

def test_rent_goes_to_owner():
    game = make_game()
    game.state.owner[3] = 1
    play_turn(game, (1, 2))
    assert game.state.players[0].money == 1496
    assert game.state.players[1].money == 1504
    assert game.players[0].seen == []  # чужую клетку купить не предлагают


def test_no_rent_on_own_cell():
    game = make_game()
    game.state.owner[3] = 0
    play_turn(game, (1, 2))
    assert game.state.players[0].money == 1500


def test_utility_rent_uses_current_roll():
    game = make_game()
    game.state.owner[12] = 1
    game.state.players[0].position = 3
    play_turn(game, (4, 5))
    assert game.state.players[1].money == 1500 + 4 * 9


def test_owner_in_jail_still_collects_rent():
    game = make_game()
    game.state.owner[3] = 1
    game.state.players[1].in_jail = True
    play_turn(game, (1, 2))
    assert game.state.players[1].money == 1504


# ---------- Жадный бот ----------

def test_greedy_choices():
    bot = GreedyPlayer()
    state = GameState(2)
    assert bot.decide(state, [BUY, END]) == BUY
    assert bot.decide(state, [PAY_JAIL, ROLL]) == PAY_JAIL


def test_greedy_buys_every_free_cell_it_lands_on():
    game = Game([GreedyPlayer(), GreedyPlayer()], seed=1)
    for player in game.state.players:
        player.money = 100_000  # чтобы денег точно хватало
    for turn in range(200):
        index = turn % 2
        game.play_turn(index)
        position = game.state.players[index].position
        if position in PROPERTIES:
            assert game.state.owner[position] is not BANK


def test_money_balance_with_purchases_and_rent():
    for seed in range(50):
        game = Game([GreedyPlayer(), RandomPlayer(seed), GreedyPlayer()], seed=seed)
        for _ in range(100):
            game.play_round()
            assert game.state.total_money() == 4500


def test_bank_receives_exactly_the_price():
    # Одна покупка каждой клетки: в банк уходит ровно её цена.
    for position in PROPERTIES:
        game = make_game()
        player = game.state.players[0]
        game._buy(player, position)
        assert game.state.bank_money == BOARD[position].price
