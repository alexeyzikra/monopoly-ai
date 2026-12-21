"""Кубики, движение, старт, налоги, тюрьма и баланс денег."""

import pytest
from helpers import make_game, play_turn

from monopoly.actions import BUILD, BUY, PAY_JAIL, ROLL
from monopoly.engine import Game
from monopoly.players import Player, RandomPlayer


def put_in_jail(player, attempts=0):
    player.position = 10
    player.in_jail = True
    player.jail_attempts = attempts


# ---------- Движение ----------

def test_simple_move():
    game = make_game()
    play_turn(game, (3, 4))
    assert game.state.players[0].position == 7
    assert game.state.players[1].position == 0


def test_double_gives_another_roll():
    game = make_game()
    play_turn(game, (1, 1), (2, 3))
    assert game.state.players[0].position == 7


def test_three_doubles_lead_to_jail():
    game = make_game()
    play_turn(game, (1, 1), (5, 5), (4, 4))
    player = game.state.players[0]
    assert player.in_jail
    assert player.position == 10


@pytest.mark.parametrize("start, end", [(38, 5), (33, 0)])
def test_go_bonus(start, end):
    # И проход старта, и остановка ровно на нём дают 200.
    game = make_game()
    player = game.state.players[0]
    player.position = start
    play_turn(game, (3, 4))
    assert player.position == end
    assert player.money == 1700


@pytest.mark.parametrize("start, tax", [(1, 200), (35, 100)])
def test_taxes(start, tax):
    game = make_game()
    player = game.state.players[0]
    player.position = start
    play_turn(game, (1, 2))
    assert player.money == 1500 - tax
    assert game.state.bank_money == tax


# ---------- Тюрьма ----------

def test_go_to_jail_cell_ends_the_turn_even_after_double():
    game = make_game()
    player = game.state.players[0]
    player.position = 22
    play_turn(game, (4, 4))
    assert player.in_jail
    assert player.position == 10
    assert player.money == 1500  # бонуса за старт нет


def test_just_visiting_is_not_jail():
    game = make_game()
    play_turn(game, (4, 6))
    assert game.state.players[0].position == 10
    assert not game.state.players[0].in_jail


def test_pay_to_leave_jail_then_roll_as_usual():
    game = make_game(PAY_JAIL)
    player = game.state.players[0]
    put_in_jail(player)
    play_turn(game, (1, 1), (3, 5))  # после оплаты дубль работает как обычно
    assert not player.in_jail
    assert player.position == 20
    assert player.money == 1450


def test_double_frees_from_jail_without_extra_roll():
    game = make_game(ROLL)
    player = game.state.players[0]
    put_in_jail(player)
    play_turn(game, (5, 5))
    assert not player.in_jail
    assert player.position == 20
    assert player.money == 1500


def test_failed_attempt_keeps_player_in_jail():
    game = make_game(ROLL)
    player = game.state.players[0]
    put_in_jail(player)
    play_turn(game, (1, 2))
    assert player.in_jail
    assert player.position == 10
    assert player.jail_attempts == 1


def test_third_failure_forces_payment_and_move():
    game = make_game(ROLL)
    player = game.state.players[0]
    put_in_jail(player, attempts=2)
    play_turn(game, (4, 6))
    assert not player.in_jail
    assert player.position == 20
    assert player.money == 1450


def test_poor_player_can_only_roll():
    game = make_game()  # ответов нет: движок не должен ничего спрашивать
    player = game.state.players[0]
    player.money = 49
    put_in_jail(player)
    play_turn(game, (1, 2))
    assert player.in_jail
    assert game.players[0].seen == []


def test_exactly_fifty_is_enough_to_leave_jail():
    game = make_game(PAY_JAIL)
    player = game.state.players[0]
    player.money = 50
    put_in_jail(player)
    play_turn(game, (4, 6))
    assert game.players[0].seen == [[PAY_JAIL, ROLL]]
    assert not player.in_jail
    assert player.money == 0


@pytest.mark.parametrize("answer, rolls", [
    (PAY_JAIL, (4, 6)), (ROLL, (5, 5)), (ROLL, (4, 6)),
])
def test_attempts_are_reset_after_leaving_jail(answer, rolls):
    # Оплата, дубль и третья неудача: счётчик обнуляется при любом выходе.
    game = make_game(answer)
    player = game.state.players[0]
    put_in_jail(player, attempts=2)
    play_turn(game, rolls)
    assert not player.in_jail
    assert player.jail_attempts == 0


# ---------- Решения игроков ----------

def test_player_sees_legal_actions():
    game = make_game(ROLL)
    put_in_jail(game.state.players[0])
    play_turn(game, (1, 2))
    assert game.players[0].seen == [[PAY_JAIL, ROLL]]


def test_illegal_action_is_rejected():
    game = make_game(BUY)
    put_in_jail(game.state.players[0])
    with pytest.raises(ValueError):
        play_turn(game)


def test_player_cannot_extend_legal_actions():
    class Cheater(Player):
        def decide(self, state, legal_actions):
            legal_actions.append(BUILD[39])
            return BUILD[39]

    game = make_game()
    game.players[0] = Cheater()
    put_in_jail(game.state.players[0])
    with pytest.raises(ValueError):
        play_turn(game)
    assert game.state.houses[39] == 0


@pytest.mark.parametrize("answer", [1.0, True, "1", None, -1, 104, [1]])
def test_answer_must_be_a_legal_integer(answer):
    game = make_game(answer)
    with pytest.raises(ValueError):
        play_turn(game, (1, 2))  # можно BUY (1) или END (0)
    assert game.state.owner[3] is None


def test_numpy_like_integer_is_accepted():
    class Integer:  # np.argmax() возвращает похожий объект, а не int
        def __index__(self):
            return BUY

    game = make_game(Integer())
    play_turn(game, (1, 2))
    assert game.state.owner[3] == 0


def test_bot_with_the_same_seed_does_not_depend_on_dice():
    # Для каждого значения первого кубика бот должен выбирать оба варианта
    # примерно поровну, даже если seed у него и у партии один.
    choices = {value: [] for value in range(1, 7)}
    for seed in range(6_000):
        first, _ = Game([None, None], seed=seed)._roll_dice()
        choices[first].append(RandomPlayer(seed).decide(None, [0, 1]))
    for picked in choices.values():
        assert 0.4 < sum(picked) / len(picked) < 0.6


# ---------- Целые партии ----------

def play_random_game(seed):
    game = Game([RandomPlayer(seed + i) for i in range(4)], seed=seed)
    history = []
    while game.state.round < 50:
        game.play_round()
        history.append([(p.position, p.money, p.in_jail) for p in game.state.players])
    return history


def test_same_seed_repeats_the_game():
    assert play_random_game(7) == play_random_game(7)
    assert play_random_game(7) != play_random_game(8)


@pytest.mark.parametrize("num_players", [2, 3, 4])
def test_money_balance(num_players):
    for seed in range(50):
        game = Game([RandomPlayer(i) for i in range(num_players)], seed=seed)
        for _ in range(100):
            game.play_round()
            assert game.state.total_money() == 1500 * num_players


def test_dice_are_fair():
    game = make_game()
    counts = [0] * 7
    for _ in range(30_000):
        for value in game._roll_dice():
            counts[value] += 1
    assert counts[0] == 0
    # Ожидаем по 10 000 каждого числа, допускаем отклонение 5%.
    assert all(9_500 < count < 10_500 for count in counts[1:])


def test_play_stops_at_round_limit():
    game = Game([RandomPlayer(0), RandomPlayer(1)], seed=0, max_rounds=30)
    game.play()
    assert game.state.round == 30
