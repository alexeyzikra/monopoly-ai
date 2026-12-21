"""Капитал, результат партии и лог."""

from helpers import give, make_game

from monopoly.engine import BANKRUPTCY, ROUND_LIMIT, Game
from monopoly.players import GreedyPlayer, RandomPlayer
from monopoly.rules import net_worth
from monopoly.state import HOTEL


def test_net_worth():
    state = make_game().state
    give(state, 0, 5, 37, 39)
    state.mortgaged[5] = True
    state.houses[37], state.houses[39] = 4, HOTEL
    # деньги + вокзал за полцены + две улицы + 9 построек по 200
    assert net_worth(state, 0) == 1500 + 100 + 350 + 400 + 9 * 200
    assert net_worth(state, 1) == 1500


def test_mortgage_does_not_change_net_worth():
    # Деньги за залог равны потере в цене клетки: капитал не накрутить.
    game = make_game()
    give(game.state, 0, 39)
    before = net_worth(game.state, 0)
    game._transfer(None, 0, 200)
    game.state.mortgaged[39] = True
    assert net_worth(game.state, 0) == before


def finished_game(*money):
    """Партия, у которой уже кончились круги."""
    game = make_game()
    game.max_rounds = 0
    for player, amount in zip(game.state.players, money):
        player.money = amount
    return game


def test_richest_wins_at_round_limit():
    result = finished_game(1000, 2000).play()
    assert result.winner == 1
    assert result.reason == ROUND_LIMIT
    assert result.net_worths == (1000, 2000)


def test_equal_net_worths_are_a_draw():
    assert finished_game(1500, 1500).play().winner is None


def test_last_player_wins_by_bankruptcy():
    game = make_game()
    game.state.players[0].bankrupt = True
    game.state.players[0].money = 0
    game.state.players[1].money = 1
    result = game.play()
    assert (result.winner, result.reason) == (1, BANKRUPTCY)
    assert result.net_worths == (0, 1)


def test_result_is_repeatable():
    def play(seed):
        return Game([GreedyPlayer(), RandomPlayer(5)], seed=seed).play()

    assert play(3) == play(3)
    assert len({play(seed) for seed in range(10)}) > 1


def test_log_does_not_affect_the_game():
    def play(log):
        return Game([GreedyPlayer(), RandomPlayer(5)], seed=3, log=log).play()

    lines = []
    assert play(lines.append) == play(None)
    assert lines[0] == "Круг 1, игрок 0: 1500$, GO"
    assert lines[-1].startswith("Конец:")


def test_engine_is_silent_without_log(capsys):
    Game([GreedyPlayer(), GreedyPlayer()], seed=1).play()
    assert capsys.readouterr().out == ""
