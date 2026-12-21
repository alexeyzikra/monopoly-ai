"""Движок: ведёт партию и единственный меняет её состояние."""

import random

from monopoly.actions import BUY, ROLL
from monopoly.board import BOARD, BOARD_SIZE, GO_TO_JAIL, JAIL_POSITION, TAX
from monopoly.rules import (
    GO_BONUS,
    JAIL_FINE,
    MAX_JAIL_ATTEMPTS,
    legal_actions,
    rent,
)
from monopoly.state import BANK, PHASE_BUY, PHASE_JAIL, GameState


class Game:
    """Одна партия.

    players    -- список объектов Player, порядок в списке = порядок ходов
    seed       -- число, по которому повторяются все броски кубиков
    max_rounds -- сколько кругов играть (круг = по одному ходу каждого)
    """

    def __init__(self, players, seed=None, max_rounds=200):
        self.players = players
        self.max_rounds = max_rounds
        self.state = GameState(len(players))
        self.rng = random.Random(seed)

    # ---------- Ход партии ----------

    def play(self):
        """Сыграть партию до конца."""
        while self.state.round < self.max_rounds:
            self.play_round()

    def play_round(self):
        for index in range(len(self.players)):
            self.play_turn(index)
        self.state.round += 1

    def play_turn(self, index):
        """Полный ход одного игрока, включая дополнительные броски за дубли."""
        self.state.current_player = index
        player = self.state.player

        if not player.in_jail:
            self._roll_and_move(player)
        elif self._ask(PHASE_JAIL) == ROLL:
            self._roll_in_jail(player)
        else:
            self._pay_fine_and_leave(player)
            self._roll_and_move(player)

    # ---------- Вопрос игроку ----------

    def _ask(self, phase):
        """Спросить текущего игрока и проверить, что ответ разрешён."""
        state = self.state
        state.phase = phase
        legal = legal_actions(state)
        if len(legal) == 1:
            return legal[0]  # выбора нет, спрашивать незачем

        action = self.players[state.current_player].decide(state, legal)
        if action not in legal:
            raise ValueError(f"Действие {action} не разрешено, можно: {legal}")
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
                self._send_to_jail(player)
                return
            self._move(player, first + second)
            if not is_double or player.in_jail:
                return

    def _move(self, player, steps):
        position = player.position + steps
        if position >= BOARD_SIZE:
            position -= BOARD_SIZE
            self._transfer(BANK, player.index, GO_BONUS)
        player.position = position
        self._land(player, steps)

    def _land(self, player, dice_total):
        """Выполнить то, что требует клетка, на которой остановился игрок."""
        cell = BOARD[player.position]
        if cell.price > 0:
            self._land_on_property(player, dice_total)
        elif cell.kind == TAX:
            self._transfer(player.index, BANK, cell.tax)
        elif cell.kind == GO_TO_JAIL:
            self._send_to_jail(player)

    # ---------- Покупка и аренда ----------

    def _land_on_property(self, player, dice_total):
        position = player.position
        owner = self.state.owner[position]
        if owner is BANK:
            if self._ask(PHASE_BUY) == BUY:
                self._buy(player, position)
        elif owner != player.index:
            amount = rent(self.state, position, dice_total)
            self._transfer(player.index, owner, amount)

    def _buy(self, player, position):
        self._transfer(player.index, BANK, BOARD[position].price)
        self.state.owner[position] = player.index

    # ---------- Тюрьма ----------

    def _send_to_jail(self, player):
        player.position = JAIL_POSITION  # напрямую, без бонуса за старт
        player.in_jail = True
        player.jail_attempts = 0

    def _roll_in_jail(self, player):
        """Попытка выйти по дублю. Дополнительного броска дубль не даёт."""
        first, second = self._roll_dice()
        if first == second:
            player.in_jail = False
        else:
            player.jail_attempts += 1
            if player.jail_attempts < MAX_JAIL_ATTEMPTS:
                return  # остаёмся в тюрьме до следующего хода
            self._pay_fine_and_leave(player)
        self._move(player, first + second)

    def _pay_fine_and_leave(self, player):
        self._transfer(player.index, BANK, JAIL_FINE)
        player.in_jail = False

    # ---------- Деньги ----------

    def _transfer(self, payer, receiver, amount):
        """Единственное место, где деньги переходят из рук в руки.

        payer и receiver -- номер игрока или BANK.
        Пока деньги игрока могут уйти в минус: долги появятся на этапе 6.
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
