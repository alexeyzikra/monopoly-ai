"""Кодирование: каждое число должно стоять на своём месте."""

import copy

import numpy as np
import pytest

from ai.encoder import INPUT_SIZE, encode
from monopoly.board import PROPERTIES
from monopoly.engine import Game
from monopoly.players import RandomPlayer
from monopoly.state import PHASE_BUY, PHASE_DEBT, GameState


def expected(values):
    """Массив из нулей, где заданы только числа из словаря {индекс: значение}."""
    x = np.zeros(INPUT_SIZE, dtype=np.float32)
    for index, value in values.items():
        x[index] = value
    return x


def test_every_number_is_in_its_place():
    # Номера написаны числами специально. Если порядок входов изменится,
    # обученные сети сломаются, и этот тест должен упасть.
    state = GameState(4)
    state.current_player = 2
    state.phase = PHASE_DEBT
    state.round = 50
    state.debt = 300
    state.houses_left, state.hotels_left = 16, 9

    state.owner[1], state.houses[1] = 2, 3          # моя, первая из 28
    state.owner[39], state.mortgaged[39] = 1, True  # последняя из 28

    me, after_me, bankrupt, before_me = (state.players[i] for i in (2, 3, 0, 1))
    me.money, me.position = 750, 10
    me.in_jail, me.jail_attempts = True, 1
    after_me.money, after_me.position = 3000, 5     # чужая позиция не видна
    bankrupt.money, bankrupt.bankrupt = 0, True
    before_me.money = 150

    assert INPUT_SIZE == 232
    np.testing.assert_allclose(encode(state), expected({
        0: 1, 4: 0.6,                  # клетка 1: место 0 (я), 3 дома из 5
        165: 1, 167: 1,                # клетка 39: место 3, залог
        168: 0.5, 169: 1, 170: 0.5,    # я: деньги, тюрьма, попытки
        172: 2,                        # игрок 3
        179: 1,                        # игрок 0, банкрот
        180: 0.1,                      # игрок 1
        194: 1,                        # позиция 10
        227: 1,                        # фаза долга
        228: 0.25, 229: 0.5, 230: 0.75, 231: 0.2,
    }))


def test_empty_seats_look_bankrupt():
    x = encode(GameState(2))
    assert x[168:184].reshape(4, 4).tolist() == [
        [1, 0, 0, 0], [1, 0, 0, 0], [0, 0, 0, 1], [0, 0, 0, 1],
    ]


@pytest.mark.parametrize("num_players", [2, 3, 4])
def test_seat_at_the_table_does_not_matter(num_players):
    """Повернём стол вместе с игроками: вход сети должен остаться прежним."""
    state = GameState(num_players)
    for i, position in enumerate(PROPERTIES):
        state.owner[position] = [None, *range(num_players)][i % (num_players + 1)]
    for player in state.players:
        player.money = 100 * (player.index + 1)
        player.position = player.index + 5
    before = encode(state)

    for shift in range(1, num_players):
        turned = copy.deepcopy(state)
        turned.current_player = shift
        turned.players = [state.players[(i - shift) % num_players]
                          for i in range(num_players)]
        turned.owner = [None if o is None else (o + shift) % num_players
                        for o in state.owner]
        np.testing.assert_array_equal(encode(turned), before)


def test_input_is_valid_during_real_games():
    class CheckingPlayer(RandomPlayer):
        def decide(self, state, legal_actions):
            x = encode(state)
            assert x.shape == (232,) and x.dtype == np.float32
            assert np.isfinite(x).all() and (x >= 0).all()
            owners = x[:168].reshape(28, 6)[:, :4]
            assert owners.sum() == sum(o is not None for o in state.owner)
            assert x[184:224].sum() == 1 and x[224:228].sum() == 1
            phases.add(state.phase)
            return super().decide(state, legal_actions)

    phases = set()
    for seed in range(5):
        for count in (2, 3, 4):
            players = [CheckingPlayer(seed * 10 + i) for i in range(count)]
            Game(players, seed=seed, max_rounds=60).play()
    assert phases == {0, 1, 2, 3}


def test_result_does_not_follow_later_changes():
    state = GameState(2)
    state.phase = PHASE_BUY
    x = encode(state)
    state.player.money = 0
    assert x[168] == 1
