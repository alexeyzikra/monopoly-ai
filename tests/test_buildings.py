"""Дома, отели, залог, выкуп и фаза управления."""

import pytest
from helpers import check_state, give, make_game, play_turn

from monopoly.actions import BUILD, END, MORTGAGE, ROLL, SELL, UNMORTGAGE
from monopoly.board import GROUP_CELLS, PROPERTIES, RAILROADS
from monopoly.engine import MAX_MANAGE_ACTIONS, Game
from monopoly.players import GreedyPlayer, Player, RandomPlayer
from monopoly.rules import legal_actions, unmortgage_cost
from monopoly.state import HOTEL, PHASE_JAIL, PHASE_MANAGE


def make_owner(*positions, answers=()):
    """Партия, где игрок 0 владеет клетками и сейчас управляет имуществом."""
    game = make_game(*answers)
    give(game.state, 0, *positions)
    game.state.phase = PHASE_MANAGE
    return game


def set_houses(state, levels):
    """Поставить дома и отели, взяв их из запаса банка."""
    for position, houses in levels.items():
        state.houses[position] = houses
        if houses == HOTEL:
            state.hotels_left -= 1
        else:
            state.houses_left -= houses


def manage(game, *answers):
    """Выполнить фазу управления с заданными ответами игрока 0."""
    game.players[0].answers = list(answers)
    game._manage(game.state.players[0])
    assert game.players[0].answers == [], "не все действия были запрошены"


# ---------- Стройка ----------

def test_cannot_build_without_monopoly():
    game = make_owner(37)
    assert BUILD[37] not in legal_actions(game.state)


def test_build_house():
    game = make_owner(37, 39)
    manage(game, BUILD[39])
    state = game.state
    assert state.houses[39] == 1
    assert state.houses_left == 31
    assert state.players[0].money == 1300


def test_build_evenly():
    game = make_owner(37, 39)
    set_houses(game.state, {39: 1})
    legal = legal_actions(game.state)
    assert BUILD[37] in legal
    assert BUILD[39] not in legal


def test_cannot_build_if_group_has_mortgage():
    game = make_owner(37, 39)
    game.state.mortgaged[37] = True
    assert BUILD[39] not in legal_actions(game.state)


@pytest.mark.parametrize("money, allowed", [(200, True), (199, False)])
def test_need_money_to_build(money, allowed):
    game = make_owner(37, 39)
    game.state.players[0].money = money
    assert (BUILD[39] in legal_actions(game.state)) == allowed


def test_hotel_returns_four_houses():
    game = make_owner(37, 39)
    set_houses(game.state, {37: 4, 39: 4})
    manage(game, BUILD[39])
    state = game.state
    assert state.houses[39] == HOTEL
    assert (state.houses_left, state.hotels_left) == (28, 11)
    assert BUILD[39] not in legal_actions(state)  # выше отеля не строят


def test_no_houses_left_in_bank():
    game = make_owner(37, 39)
    game.state.houses_left = 0
    assert BUILD[39] not in legal_actions(game.state)


def test_hotel_needs_hotel_in_stock_not_houses():
    game = make_owner(37, 39)
    set_houses(game.state, {37: 4, 39: 4})
    game.state.houses_left = 0
    assert BUILD[39] in legal_actions(game.state)
    game.state.hotels_left = 0
    assert BUILD[39] not in legal_actions(game.state)


# ---------- Продажа ----------

def test_sell_house_for_half_price():
    game = make_owner(37, 39)
    set_houses(game.state, {37: 1, 39: 2})
    assert SELL[37] not in legal_actions(game.state)  # продаём равномерно
    manage(game, SELL[39])
    assert game.state.houses[39] == 1
    assert game.state.houses_left == 30
    assert game.state.players[0].money == 1600


def test_sell_hotel_turns_it_into_four_houses():
    game = make_owner(37, 39)
    set_houses(game.state, {37: 5, 39: 5})
    manage(game, SELL[39])
    state = game.state
    assert state.houses[39] == 4
    assert (state.houses_left, state.hotels_left) == (28, 11)
    assert state.players[0].money == 1600


def test_sell_hotel_when_bank_has_no_houses():
    # Менять отель не на что, поэтому продаётся вся группа: 5 + 4 постройки.
    game = make_owner(37, 39)
    set_houses(game.state, {37: 4, 39: 5})
    game.state.houses_left = 3
    manage(game, SELL[39])
    state = game.state
    assert (state.houses[37], state.houses[39]) == (0, 0)
    assert (state.houses_left, state.hotels_left) == (7, 12)
    assert state.players[0].money == 1500 + 9 * 100


def test_four_houses_in_bank_are_enough_to_sell_hotel():
    game = make_owner(37, 39)
    set_houses(game.state, {37: 4, 39: 5})
    game.state.houses_left = 4
    manage(game, SELL[39])
    state = game.state
    assert (state.houses[37], state.houses[39]) == (4, 4)
    assert (state.houses_left, state.hotels_left) == (0, 12)
    assert state.players[0].money == 1600


# ---------- Залог и выкуп ----------

def test_mortgage_and_unmortgage():
    game = make_owner(39)
    manage(game, MORTGAGE[39])
    assert game.state.mortgaged[39]
    assert game.state.players[0].money == 1700
    assert legal_actions(game.state) == [END, UNMORTGAGE[39]]

    manage(game, UNMORTGAGE[39])
    assert not game.state.mortgaged[39]
    assert game.state.players[0].money == 1480  # залог обошёлся в 20


@pytest.mark.parametrize("position, cost", [(1, 33), (39, 220), (12, 83), (37, 193)])
def test_unmortgage_cost_rounds_up(position, cost):
    assert unmortgage_cost(position) == cost


def test_need_money_to_unmortgage():
    game = make_owner(39)
    game.state.mortgaged[39] = True
    game.state.players[0].money = 219
    assert legal_actions(game.state) == [END]


def test_cannot_mortgage_while_group_has_houses():
    game = make_owner(37, 39)
    set_houses(game.state, {39: 1})
    legal = legal_actions(game.state)
    assert MORTGAGE[37] not in legal
    assert MORTGAGE[39] not in legal


def test_railroads_can_be_mortgaged_but_not_built():
    game = make_owner(*RAILROADS)
    assert legal_actions(game.state) == [END] + [MORTGAGE[i] for i in RAILROADS]


# ---------- Фаза управления ----------

def test_only_own_property_is_offered():
    game = make_owner(39)
    give(game.state, 1, 1, 3)
    assert legal_actions(game.state) == [END, MORTGAGE[39]]


def test_manage_happens_once_at_the_end_of_turn():
    game = make_owner(39)
    play_turn(game, (1, 1), (2, 3))  # два броска, но управление одно
    assert game.players[0].seen == [[END, MORTGAGE[39]]]


def test_manage_works_in_jail():
    # Наличных на штраф нет, но Boardwalk можно заложить, поэтому сначала
    # движок спрашивает о тюрьме. Игрок бросает, остаётся в тюрьме и управляет.
    game = make_owner(39, answers=[ROLL])
    player = game.state.players[0]
    player.position, player.in_jail, player.money = 10, True, 0
    play_turn(game, (1, 2))
    assert player.in_jail
    assert game.players[0].phases == [PHASE_JAIL, PHASE_MANAGE]
    assert game.players[0].seen == [[ROLL, MORTGAGE[39]], [END, MORTGAGE[39]]]


def test_endless_manage_is_stopped():
    class Stubborn(Player):
        calls = 0

        def decide(self, state, legal_actions):
            self.calls += 1
            return legal_actions[-1]  # заложить, выкупить, заложить...

    game = make_owner(39)
    game.players[0] = Stubborn()
    game._manage(game.state.players[0])
    assert game.players[0].calls == MAX_MANAGE_ACTIONS


# ---------- Жадный бот ----------

def test_greedy_builds_until_money_runs_out():
    game = make_owner(37, 39)
    game.players[0] = GreedyPlayer()
    game._manage(game.state.players[0])
    assert game.state.houses[37] + game.state.houses[39] == 7  # 1500 // 200
    assert game.state.players[0].money == 100


def test_greedy_starts_with_the_most_expensive_street():
    game = make_owner(1, 3, 37, 39)
    game.state.players[0].money = 200
    game.players[0] = GreedyPlayer()
    game._manage(game.state.players[0])
    assert game.state.houses[39] == 1
    assert game.state.houses[1] == game.state.houses[3] == 0


def test_greedy_unmortgages():
    game = make_owner(39)
    game.state.mortgaged[39] = True
    game.players[0] = GreedyPlayer()
    game._manage(game.state.players[0])
    assert not game.state.mortgaged[39]
    assert game.state.players[0].money == 1280


# ---------- Целые партии ----------

def test_state_stays_correct_in_normal_games():
    for seed in range(50):
        game = Game([GreedyPlayer(), RandomPlayer(seed), GreedyPlayer()], seed=seed)
        for _ in range(100):
            game.play_round()
            check_state(game.state, total_money=4500)


class BusyPlayer(RandomPlayer):
    """Действует наугад, но заканчивает управление, только когда выбора нет."""

    def decide(self, state, legal_actions):
        return self.rng.choice([a for a in legal_actions if a != END])


def test_state_stays_correct_under_heavy_building():
    # Сразу раздаём группы целиком и даём много денег, чтобы игроки постоянно
    # строили и продавали, а запас домов заканчивался.
    houses_ran_out = 0
    for seed in range(30):
        game = Game([BusyPlayer(seed), BusyPlayer(seed + 1)], seed=seed)
        groups = sorted({GROUP_CELLS[i] for i in PROPERTIES})
        for number, group in enumerate(groups):
            give(game.state, (number + seed) % 2, *group)
        for player in game.state.players:
            player.money = 20_000
        for _ in range(100):
            game.play_round()
            check_state(game.state, total_money=40_000)
            houses_ran_out += game.state.houses_left == 0
    assert houses_ran_out > 0  # редкий случай действительно проверен
