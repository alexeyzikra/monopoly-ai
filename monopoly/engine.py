"""Движок: ведёт партию и единственный меняет её состояние."""

import random
from dataclasses import dataclass
from operator import index as to_int

from monopoly.actions import ACTIONS, BUY, END, ROLL, action_name
from monopoly.board import (
    BOARD,
    BOARD_SIZE,
    GO_TO_JAIL,
    GROUP_CELLS,
    JAIL_POSITION,
    PROPERTIES,
    TAX,
)
from monopoly.rules import (
    GO_BONUS,
    JAIL_FINE,
    MAX_JAIL_ATTEMPTS,
    legal_actions,
    liquidation_value,
    mortgage_value,
    net_worth,
    rent,
    sale_price,
    unmortgage_cost,
)
from monopoly.state import (
    BANK,
    HOTEL,
    PHASE_BUY,
    PHASE_DEBT,
    PHASE_JAIL,
    PHASE_MANAGE,
    GameState,
)

# Предохранитель: без него игрок мог бы сотни раз подряд
# закладывать и выкупать одну клетку за один ход.
MAX_MANAGE_ACTIONS = 50

# Причины окончания партии.
BANKRUPTCY = "bankruptcy"
ROUND_LIMIT = "round_limit"


@dataclass(frozen=True, slots=True)
class GameResult:
    """Итог партии."""

    winner: int | None            # номер победителя или None при ничьей
    reason: str                   # BANKRUPTCY или ROUND_LIMIT
    rounds: int                   # сколько полных кругов сыграно
    net_worths: tuple[int, ...]   # капитал каждого игрока, у банкрота 0


class Game:
    """Одна партия.

    players    -- список объектов Player, порядок в списке = порядок ходов
    seed       -- число, по которому повторяются все броски кубиков
    max_rounds -- сколько кругов играть (круг = по одному ходу каждого)
    log        -- функция, которая получает строки с событиями, например print;
                  None отключает лог
    """

    def __init__(self, players, seed=None, max_rounds=200, log=None):
        self.players = players
        self.log = log
        self.max_rounds = max_rounds
        self.state = GameState(len(players))
        self.rng = random.Random(seed)

    # ---------- Ход партии ----------

    def play(self):
        """Играть до одного игрока или до лимита кругов. Вернуть GameResult."""
        while self.state.round < self.max_rounds and not self._one_player_left():
            self.play_round()
        return self._result()

    def _result(self):
        state = self.state
        worths = tuple(net_worth(state, p.index) for p in state.players)
        best = max(worths)
        if self._one_player_left():
            reason = BANKRUPTCY
            winner = next(p.index for p in state.players if not p.bankrupt)
        else:
            reason = ROUND_LIMIT
            winner = worths.index(best) if worths.count(best) == 1 else None
        if self.log:
            self.log(f"Конец: {reason}, победитель {winner}, капиталы {worths}")
        return GameResult(winner, reason, state.round, worths)

    def play_round(self):
        """Один ход каждого, кто ещё в игре."""
        for player in self.state.players:
            if player.bankrupt:
                continue
            self.play_turn(player.index)
            if player.bankrupt and self._one_player_left():
                return  # партия окончена посреди круга
        self.state.round += 1

    def _one_player_left(self):
        return sum(not p.bankrupt for p in self.state.players) == 1

    def play_turn(self, index):
        """Полный ход: броски (с дополнительными за дубли), затем управление."""
        self.state.current_player = index
        player = self.state.player
        if self.log:
            self.log(f"Круг {self.state.round + 1}, игрок {index}: "
                     f"{player.money}$, {BOARD[player.position].name}")

        if not player.in_jail:
            self._roll_and_move(player)
        elif self._ask_before_spending(PHASE_JAIL, player) == ROLL:
            self._roll_in_jail(player)
        else:
            self._pay_fine_and_leave(player)
            self._roll_and_move(player)

        if not player.bankrupt:
            self._manage(player)

    # ---------- Вопрос игроку ----------

    def _ask(self, phase):
        """Спросить текущего игрока и проверить, что ответ разрешён."""
        state = self.state
        state.phase = phase
        legal = legal_actions(state)
        if len(legal) == 1:
            action = legal[0]  # выбора нет, спрашивать незачем
        else:
            # Отдаём копию: иначе игрок мог бы дописать в список своё действие.
            answer = self.players[state.current_player].decide(state, legal.copy())
            action = self._check_answer(answer, legal)

        if self.log and action != END:
            self.log(f"  действие: {action_name(action)}")
        return action

    def _ask_before_spending(self, phase, player):
        """Вопрос о покупке (PHASE_BUY) или выходе из тюрьмы (PHASE_JAIL).

        Если наличных не хватает, игрок может сначала продавать и закладывать.
        Такие ответы движок выполняет и спрашивает снова, пока не получит
        обычный ответ фазы: BUY, END, PAY_JAIL или ROLL. Цикл конечен:
        каждая продажа или залог уменьшает имущество, а когда денег хватает,
        продажу и залог больше не предлагают.
        """
        while True:
            action = self._ask(phase)
            if ACTIONS[action][1] is None:  # общее действие, а не с клеткой
                return action
            self._change_property(player, action)

    @staticmethod
    def _check_answer(answer, legal):
        """Вернуть ответ игрока обычным int или вызвать ValueError."""
        try:
            action = to_int(answer)  # подходит и целое из NumPy, но не 1.0
        except TypeError:
            action = None
        if action not in legal or isinstance(answer, bool):
            raise ValueError(f"Действие {answer!r} не разрешено, можно: {legal}")
        return action

    # ---------- Кубики и движение ----------

    def _roll_dice(self):
        # random() в [0, 1), поэтому int(random() * 6) даёт 0..5.
        # Это заметно быстрее, чем randint(1, 6).
        roll = self.rng.random
        return int(roll() * 6) + 1, int(roll() * 6) + 1

    def _roll_and_move(self, player):
        """Обычный ход: дубль даёт ещё бросок, третий дубль ведёт в тюрьму."""
        for roll_number in (1, 2, 3):
            first, second = self._roll_dice()
            is_double = first == second
            if is_double and roll_number == 3:
                if self.log:
                    self.log(f"  выпало {first + second} ({first}+{second}): "
                             "третий дубль")
                self._send_to_jail(player)
                return
            self._move(player, first, second)
            if not is_double or player.in_jail or player.bankrupt:
                return

    def _move(self, player, first, second):
        steps = first + second
        position = player.position + steps
        if position >= BOARD_SIZE:
            position -= BOARD_SIZE
            self._transfer(BANK, player.index, GO_BONUS)
        player.position = position
        if self.log:
            self.log(f"  выпало {steps} ({first}+{second}): "
                     f"{BOARD[position].name}")
        self._land(player, steps)

    def _land(self, player, dice_total):
        """Выполнить то, что требует клетка, на которой остановился игрок."""
        cell = BOARD[player.position]
        if cell.price > 0:
            self._land_on_property(player, dice_total)
        elif cell.kind == TAX:
            self._charge(player, BANK, cell.tax)
        elif cell.kind == GO_TO_JAIL:
            self._send_to_jail(player)

    # ---------- Покупка и аренда ----------

    def _land_on_property(self, player, dice_total):
        position = player.position
        owner = self.state.owner[position]
        if owner is BANK:
            if self._ask_before_spending(PHASE_BUY, player) == BUY:
                self._buy(player, position)
        elif owner != player.index:
            amount = rent(self.state, position, dice_total)
            self._charge(player, owner, amount)

    def _buy(self, player, position):
        self._transfer(player.index, BANK, BOARD[position].price)
        self.state.owner[position] = player.index

    # ---------- Управление имуществом ----------

    def _manage(self, player):
        """Конец хода: игрок выбирает действия по одному, пока не скажет END."""
        for _ in range(MAX_MANAGE_ACTIONS):
            action = self._ask(PHASE_MANAGE)
            if action == END:
                return
            self._change_property(player, action)

    def _change_property(self, player, action):
        kind, position = ACTIONS[action]
        if kind == "build":
            self._build(player, position)
        elif kind == "sell":
            self._sell(player, position)
        elif kind == "mortgage":
            self.state.mortgaged[position] = True
            self._transfer(BANK, player.index, mortgage_value(position))
        else:
            self.state.mortgaged[position] = False
            self._transfer(player.index, BANK, unmortgage_cost(position))

    def _build(self, player, position):
        state = self.state
        self._transfer(player.index, BANK, BOARD[position].house_cost)
        state.houses[position] += 1
        if state.houses[position] == HOTEL:
            state.hotels_left -= 1
            state.houses_left += 4  # четыре дома вернулись в банк
        else:
            state.houses_left -= 1

    def _sell(self, player, position):
        state = self.state
        if state.houses[position] < HOTEL:
            state.houses_left += 1
        elif state.houses_left >= 4:
            state.hotels_left += 1
            state.houses_left -= 4  # отель меняется на четыре дома
        else:
            # Менять отель не на что: продаём все постройки группы сразу.
            for other in GROUP_CELLS[position]:
                self._sell_all_houses(player, other)
            return
        state.houses[position] -= 1
        self._transfer(BANK, player.index, sale_price(position))

    def _sell_all_houses(self, player, position):
        """Вернуть в банк все постройки одной улицы за полцены."""
        state = self.state
        houses = state.houses[position]
        if houses == HOTEL:
            state.hotels_left += 1
        else:
            state.houses_left += houses
        state.houses[position] = 0
        # Отель стоил как пять домов, поэтому формула общая.
        self._transfer(BANK, player.index, houses * sale_price(position))

    # ---------- Тюрьма ----------

    def _send_to_jail(self, player):
        player.position = JAIL_POSITION  # напрямую, без бонуса за старт
        player.in_jail = True
        player.jail_attempts = 0
        if self.log:
            self.log("  отправляется в тюрьму")

    def _roll_in_jail(self, player):
        """Попытка выйти по дублю. Дополнительного броска дубль не даёт."""
        first, second = self._roll_dice()
        if first == second:
            self._leave_jail(player)
        else:
            player.jail_attempts += 1
            if player.jail_attempts < MAX_JAIL_ATTEMPTS:
                if self.log:
                    self.log(f"  выпало {first + second} ({first}+{second}): "
                             "остаётся в тюрьме")
                return
            self._pay_fine_and_leave(player)
            if player.bankrupt:
                return
        self._move(player, first, second)

    def _pay_fine_and_leave(self, player):
        self._charge(player, BANK, JAIL_FINE)
        self._leave_jail(player)

    def _leave_jail(self, player):
        player.in_jail = False
        player.jail_attempts = 0

    # ---------- Долги и банкротство ----------

    def _charge(self, player, creditor, amount):
        """Обязательный платёж: рента, налог или штраф.

        Если наличных мало, игрок продаёт и закладывает имущество.
        Если не хватит даже всего имущества, он сразу банкрот.
        """
        if self.log and amount > 0:
            receiver = "банку" if creditor is BANK else f"игроку {creditor}"
            self.log(f"  должен заплатить {amount}$ {receiver}")

        if player.money < amount:
            available = player.money + liquidation_value(self.state, player.index)
            if available < amount:
                self._go_bankrupt(player, creditor)
                return
            self._raise_money(player, creditor, amount)
        self._transfer(player.index, creditor, amount)

    def _raise_money(self, player, creditor, amount):
        """Спрашивать, что продать или заложить, пока не хватит на долг."""
        state = self.state
        state.debt = amount
        state.creditor = creditor
        while player.money < amount:
            self._change_property(player, self._ask(PHASE_DEBT))
        state.debt = 0
        state.creditor = BANK

    def _go_bankrupt(self, player, creditor):
        """Отдать всё кредитору и выйти из игры."""
        state = self.state
        for position in PROPERTIES:
            if state.owner[position] == player.index:
                self._sell_all_houses(player, position)
                state.owner[position] = creditor
                if creditor is BANK:
                    state.mortgaged[position] = False  # снова в продаже
        self._transfer(player.index, creditor, player.money)
        player.bankrupt = True
        if self.log:
            self.log(f"  игрок {player.index} банкрот")

    # ---------- Деньги ----------

    def _transfer(self, payer, receiver, amount):
        """Единственное место, где деньги переходят из рук в руки.

        payer и receiver -- номер игрока или BANK. Хватает ли денег, здесь
        не проверяется: это уже сделали legal_actions() или _charge().
        """
        state = self.state
        if payer is BANK:
            state.bank_money -= amount
        else:
            state.players[payer].money -= amount
        if receiver is BANK:
            state.bank_money += amount
        else:
            state.players[receiver].money += amount
