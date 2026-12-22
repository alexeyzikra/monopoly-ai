"""Продажа и залог, чтобы купить клетку или заплатить за выход из тюрьмы."""

import pytest
from helpers import check_state, give, make_game, play_turn

from monopoly.actions import ACTIONS, BUY, END, MORTGAGE, PAY_JAIL, ROLL, SELL
from monopoly.engine import Game
from monopoly.players import GreedyPlayer, RandomPlayer
from monopoly.state import BANK, PHASE_BUY, PHASE_JAIL, GameState


def put_in_jail(player, money):
    player.position, player.in_jail, player.money = 10, True, money


# ---------- Покупка ----------

def test_mortgage_then_buy():
    game = make_game(MORTGAGE[39], BUY)
    give(game.state, 0, 39)
    player = game.state.players[0]
    player.money = 50
    play_turn(game, (1, 2))                       # Baltic Avenue, цена 60

    assert game.players[0].phases[:2] == [PHASE_BUY, PHASE_BUY]
    assert game.players[0].seen[0] == [END, MORTGAGE[39]]   # купить пока нельзя
    assert game.players[0].seen[1] == [BUY, END]            # после залога можно
    assert game.state.owner[3] == 0
    assert game.state.mortgaged[39]
    assert player.money == 50 + 200 - 60


def test_houses_can_be_sold_to_buy():
    game = make_game(END)                         # но покупку отклонит
    state = game.state
    give(state, 0, 1, 3)
    state.houses[1] = state.houses[3] = 1
    state.houses_left = 30
    state.players[0].money = 0
    play_turn(game, (2, 4))                       # Oriental Avenue, цена 100

    # Залог закрыт: в группе стоят дома. Набрать можно 25 + 25 + 30 + 30 = 110.
    assert game.players[0].phases[0] == PHASE_BUY
    assert game.players[0].seen[0] == [END, SELL[1], SELL[3]]
    assert state.owner[6] is BANK
    assert state.houses[1] == state.houses[3] == 1  # отказ ничего не продал


@pytest.mark.parametrize("money, asked", [(30, True), (29, False)])
def test_buy_offered_only_if_price_can_be_raised(money, asked):
    game = make_game()
    give(game.state, 0, 1)                        # залог Mediterranean даёт 30
    game.state.players[0].money = money
    play_turn(game, (1, 2))                       # Baltic Avenue, цена 60
    assert (PHASE_BUY in game.players[0].phases) == asked
    assert game.state.owner[3] is BANK


# ---------- Тюрьма ----------

def test_mortgage_then_pay_jail():
    game = make_game(MORTGAGE[39], PAY_JAIL)
    give(game.state, 0, 39)
    player = game.state.players[0]
    put_in_jail(player, money=20)
    play_turn(game, (1, 2))                       # потом States Avenue, цена 140

    assert game.players[0].phases[:2] == [PHASE_JAIL, PHASE_JAIL]
    assert game.players[0].seen[0] == [ROLL, MORTGAGE[39]]
    assert game.players[0].seen[1] == [PAY_JAIL, ROLL]
    assert not player.in_jail
    assert player.position == 13
    assert player.money == 20 + 200 - 50          # от покупки отказался


@pytest.mark.parametrize("money, asked", [(20, True), (19, False)])
def test_jail_fine_offered_only_if_it_can_be_raised(money, asked):
    # Ответ ROLL нужен, только если вопрос о тюрьме будет задан.
    game = make_game(*([ROLL] if asked else []))
    give(game.state, 0, 1)                        # залог Mediterranean даёт 30
    put_in_jail(game.state.players[0], money)
    play_turn(game, (1, 2))
    assert (PHASE_JAIL in game.players[0].phases) == asked
    assert game.state.players[0].in_jail


# ---------- Боты и целые партии ----------

def test_greedy_pays_only_with_cash():
    bot = GreedyPlayer()
    state = GameState(2)
    state.phase = PHASE_BUY
    assert bot.decide(state, [END, MORTGAGE[39]]) == END
    state.phase = PHASE_JAIL
    assert bot.decide(state, [ROLL, MORTGAGE[39]]) == ROLL


class CheckedRandomPlayer(RandomPlayer):
    """Случайный бот, который проверяет списки действий в BUY и JAIL."""

    ALLOWED = {
        PHASE_BUY: {"buy", "end", "sell", "mortgage"},
        PHASE_JAIL: {"pay_jail", "roll", "sell", "mortgage"},
    }

    def __init__(self, seed):
        super().__init__(seed)
        self.raised = 0   # сколько раз продавал или закладывал ради трат

    def decide(self, state, legal_actions):
        allowed = self.ALLOWED.get(state.phase)
        if allowed is not None:
            kinds = {ACTIONS[action][0] for action in legal_actions}
            assert kinds <= allowed
            # Продажу предлагают, только пока не хватает на покупку или штраф.
            if kinds & {"sell", "mortgage"}:
                assert BUY not in legal_actions and PAY_JAIL not in legal_actions
        action = super().decide(state, legal_actions)
        if allowed is not None and ACTIONS[action][1] is not None:
            self.raised += 1
        return action


def test_random_games_raise_money_correctly():
    raised = 0
    for seed in range(100):
        players = [CheckedRandomPlayer(seed * 10 + i) for i in range(3)]
        game = Game(players, seed=seed)
        while game.state.round < 200 and not game._one_player_left():
            game.play_round()
            check_state(game.state, total_money=1500 * 3)
        raised += sum(p.raised for p in players)
    assert raised > 0   # новый путь действительно проверен
