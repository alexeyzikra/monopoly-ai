"""Долги, банкротство и окончание партии."""

import random

import pytest
from helpers import check_state, give, make_game, play_turn

from monopoly.actions import END, MORTGAGE, SELL
from monopoly.engine import Game
from monopoly.players import GreedyPlayer, Player, RandomPlayer
from monopoly.rules import liquidation_value
from monopoly.state import BANK, HOTEL, PHASE_DEBT


def game_with_rent(money, *answers):
    """Игрок 0 с деньгами money встанет на Boardwalk игрока 1 (рента 50)."""
    game = make_game(*answers)
    give(game.state, 1, 39)
    player = game.state.players[0]
    player.position = 36
    player.money = money
    return game, player


# ---------- Долг ----------

def test_exact_money_is_enough():
    game, player = game_with_rent(50)
    play_turn(game, (1, 2))
    assert player.money == 0
    assert not player.bankrupt
    assert game.players[0].seen == []


def test_debt_is_paid_by_mortgage():
    game, player = game_with_rent(10, MORTGAGE[6])
    give(game.state, 0, 6, 12)
    play_turn(game, (1, 2))
    # 10 своих + 50 залога - 50 ренты
    assert player.money == 10
    assert game.state.players[1].money == 1550
    assert game.state.mortgaged[6] and not game.state.mortgaged[12]
    # В долгу нет END; потом идёт обычное управление.
    assert game.players[0].seen[0] == [MORTGAGE[6], MORTGAGE[12]]
    assert END in game.players[0].seen[1]


def test_debt_is_paid_by_selling_houses():
    # Ответ нужен один: после него останется только SELL[3],
    # а единственный вариант движок выбирает сам.
    game, player = game_with_rent(0, SELL[1])
    give(game.state, 0, 1, 3)
    game.state.houses[1] = game.state.houses[3] = 1
    game.state.houses_left = 30
    play_turn(game, (1, 2))
    assert game.state.houses[1] == game.state.houses[3] == 0
    assert game.state.houses_left == 32
    assert player.money == 0


def test_player_sees_debt_and_creditor():
    class Debtor(Player):
        def decide(self, state, legal_actions):
            if state.phase == PHASE_DEBT:
                self.saw = (state.debt, state.creditor)
            return legal_actions[0]

    game, _ = game_with_rent(10)
    game.players[0] = Debtor()
    give(game.state, 0, 6, 12)
    play_turn(game, (1, 2))
    assert game.players[0].saw == (50, 1)
    assert (game.state.debt, game.state.creditor) == (0, BANK)


def test_any_order_of_sales_raises_exactly_liquidation_value():
    # Движок объявляет банкротство по liquidation_value(), поэтому обещанная
    # сумма должна набираться при любом порядке продаж, даже без домов в банке.
    rng = random.Random(0)
    for seed in range(200):
        game = make_game()
        game.players[0] = RandomPlayer(seed)
        state, player = game.state, game.state.players[0]
        give(state, 0, 1, 3, 5, 37, 39)
        state.houses[37], state.houses[39] = rng.choice([(5, 5), (4, 5), (3, 2)])
        state.houses[1], state.houses[3] = rng.choice([(5, 5), (1, 0), (0, 0)])
        state.houses_left = rng.choice([0, 3, 10])
        player.money = 0
        amount = liquidation_value(state, 0)
        game._charge(player, BANK, amount)
        assert not player.bankrupt
        assert player.money == 0
        assert liquidation_value(state, 0) == 0


# ---------- Банкротство ----------

def test_bankrupt_to_player():
    game, player = game_with_rent(10)
    state = game.state
    give(state, 1, 37)
    state.houses[39] = HOTEL             # рента 2000
    give(state, 0, 1, 3, 5)
    state.houses[1] = 1                  # продастся банку за 25
    state.mortgaged[5] = True
    play_turn(game, (1, 2))

    assert player.bankrupt
    assert player.money == 0
    assert state.players[1].money == 1500 + 10 + 25
    assert [state.owner[i] for i in (1, 3, 5)] == [1, 1, 1]
    assert state.houses[1] == 0
    assert state.mortgaged[5]            # залог переходит вместе с клеткой
    assert game.players[0].seen == []    # спрашивать уже не о чем


def test_bankrupt_to_bank():
    game = make_game()
    state = game.state
    player = state.players[0]
    player.position, player.money = 1, 10
    give(state, 0, 5)
    state.mortgaged[5] = True
    play_turn(game, (1, 2))              # налог 200
    assert player.bankrupt
    assert state.owner[5] is BANK
    assert not state.mortgaged[5]
    assert state.bank_money == 10


def test_bankrupt_does_not_roll_again_after_double():
    game, player = game_with_rent(0)
    player.position = 37
    play_turn(game, (1, 1))              # второго броска нет
    assert player.bankrupt


def test_bankrupt_on_jail_fine_does_not_move():
    game = make_game()
    player = game.state.players[0]
    player.position, player.in_jail = 10, True
    player.jail_attempts, player.money = 2, 49
    play_turn(game, (1, 2))
    assert player.bankrupt
    assert player.position == 10


# ---------- Окончание партии ----------

def test_bankrupt_player_is_skipped():
    game = Game([RandomPlayer(i) for i in range(3)], seed=0)
    game.state.players[1].bankrupt = True
    game.state.players[1].money = 0
    turns = []
    game.play_turn = turns.append
    game.play_round()
    assert turns == [0, 2]


def test_game_stops_when_one_player_is_left():
    game, player = game_with_rent(0)
    game._roll_dice = lambda: (1, 2)
    game.play()
    assert player.bankrupt
    assert game.state.round == 0
    assert game.state.players[1].position == 0  # второй уже не ходил


@pytest.mark.parametrize("num_players", [2, 3, 4])
def test_full_games_with_bankruptcies(num_players):
    bankruptcies = 0
    for seed in range(100):
        players = [GreedyPlayer() if i % 2 == 0 else RandomPlayer(seed + i)
                   for i in range(num_players)]
        game = Game(players, seed=seed)
        while game.state.round < 200 and not game._one_player_left():
            game.play_round()
            check_state(game.state, total_money=1500 * num_players)
        bankruptcies += sum(p.bankrupt for p in game.state.players)
    assert bankruptcies > 0
