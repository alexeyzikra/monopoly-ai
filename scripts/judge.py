"""Независимый судья: заново проигрывает партию по логу и ищет нарушения.

Специально НЕ импортирует monopoly: цены, ренты и правила записаны здесь
отдельно, иначе судья повторял бы ошибки движка.

Из лога берутся только броски и решения игроков. Остальное (позиции, деньги,
рента, владельцы, дома) судья считает сам и сравнивает с написанным.

Запуск: python scripts/play_one.py --seed 42 | python scripts/judge.py
        python scripts/judge.py лог1.txt лог2.txt
"""

import re
import sys
from collections import Counter

# название: (группа, цена, цена дома, рента без домов, 1, 2, 3, 4 дома, отель)
STREETS = {
    "Mediterranean Avenue": ("brown", 60, 50, 2, 10, 30, 90, 160, 250),
    "Baltic Avenue": ("brown", 60, 50, 4, 20, 60, 180, 320, 450),
    "Oriental Avenue": ("light", 100, 50, 6, 30, 90, 270, 400, 550),
    "Vermont Avenue": ("light", 100, 50, 6, 30, 90, 270, 400, 550),
    "Connecticut Avenue": ("light", 120, 50, 8, 40, 100, 300, 450, 600),
    "St. Charles Place": ("pink", 140, 100, 10, 50, 150, 450, 625, 750),
    "States Avenue": ("pink", 140, 100, 10, 50, 150, 450, 625, 750),
    "Virginia Avenue": ("pink", 160, 100, 12, 60, 180, 500, 700, 900),
    "St. James Place": ("orange", 180, 100, 14, 70, 200, 550, 750, 950),
    "Tennessee Avenue": ("orange", 180, 100, 14, 70, 200, 550, 750, 950),
    "New York Avenue": ("orange", 200, 100, 16, 80, 220, 600, 800, 1000),
    "Kentucky Avenue": ("red", 220, 150, 18, 90, 250, 700, 875, 1050),
    "Indiana Avenue": ("red", 220, 150, 18, 90, 250, 700, 875, 1050),
    "Illinois Avenue": ("red", 240, 150, 20, 100, 300, 750, 925, 1100),
    "Atlantic Avenue": ("yellow", 260, 150, 22, 110, 330, 800, 975, 1150),
    "Ventnor Avenue": ("yellow", 260, 150, 22, 110, 330, 800, 975, 1150),
    "Marvin Gardens": ("yellow", 280, 150, 24, 120, 360, 850, 1025, 1200),
    "Pacific Avenue": ("green", 300, 200, 26, 130, 390, 900, 1100, 1275),
    "North Carolina Avenue": ("green", 300, 200, 26, 130, 390, 900, 1100, 1275),
    "Pennsylvania Avenue": ("green", 320, 200, 28, 150, 450, 1000, 1200, 1400),
    "Park Place": ("blue", 350, 200, 35, 175, 500, 1100, 1300, 1500),
    "Boardwalk": ("blue", 400, 200, 50, 200, 600, 1400, 1700, 2000),
}
RAILROADS = ["Reading Railroad", "Pennsylvania Railroad",
             "B. & O. Railroad", "Short Line"]
UTILITIES = ["Electric Company", "Water Works"]
TAXES = {"Income Tax": 200, "Luxury Tax": 100}
BOARD = [
    "GO", "Mediterranean Avenue", "Community Chest", "Baltic Avenue",
    "Income Tax", "Reading Railroad", "Oriental Avenue", "Chance",
    "Vermont Avenue", "Connecticut Avenue",
    "Jail", "St. Charles Place", "Electric Company", "States Avenue",
    "Virginia Avenue", "Pennsylvania Railroad", "St. James Place",
    "Community Chest", "Tennessee Avenue", "New York Avenue",
    "Free Parking", "Kentucky Avenue", "Chance", "Indiana Avenue",
    "Illinois Avenue", "B. & O. Railroad", "Atlantic Avenue",
    "Ventnor Avenue", "Water Works", "Marvin Gardens",
    "Go To Jail", "Pacific Avenue", "North Carolina Avenue",
    "Community Chest", "Pennsylvania Avenue", "Short Line", "Chance",
    "Park Place", "Luxury Tax", "Boardwalk",
]
PRICE = {name: data[1] for name, data in STREETS.items()}
PRICE.update({name: 200 for name in RAILROADS})
PRICE.update({name: 150 for name in UTILITIES})
JAIL, HOTEL, FINE, GO_BONUS = 10, 5, 50, 200

TURN = re.compile(r"Круг (\d+), игрок (\d+): (-?\d+)\$, (.+)")
ROLL = re.compile(r"  выпало (\d+) \((\d)\+(\d)\): (.+)")
DEBT = re.compile(r"  должен заплатить (\d+)\$ (банку|игроку (\d+))")
ACTION = re.compile(r"  действие: (\w+)(?: (.+))?")
BROKE = re.compile(r"  игрок (\d+) банкрот")
FINISH = re.compile(r"Конец: (\w+), победитель (\w+), капиталы \((.+)\)")


def group_of(name):
    if name in RAILROADS:
        return RAILROADS
    if name in UTILITIES:
        return UTILITIES
    return [n for n in STREETS if STREETS[n][0] == STREETS[name][0]]


def unmortgage_cost(name):
    half = PRICE[name] // 2
    return half + (half + 9) // 10  # плюс 10%, доли доллара вверх


class Judge:
    def __init__(self, lines, max_rounds=200):
        self.lines = [line.rstrip("\n") for line in lines if line.strip()]
        self.max_rounds = max_rounds
        self.errors = []
        self.seen = Counter()   # какие ситуации встретились
        self.dice = Counter()
        self.where = "начало"

    def error(self, text):
        self.errors.append(f"{self.where}: {text}")

    def expect(self, ok, text):
        if not ok:
            self.error(text)
        return ok

    def run(self):
        finish = FINISH.fullmatch(self.lines[-1]) if self.lines else None
        if not finish:
            self.error("в логе нет строки «Конец»")
            return self
        worths = [int(x) for x in finish[3].split(",") if x.strip()]
        self.count = len(worths)
        self.cash = [1500] * self.count
        self.pos = [0] * self.count
        self.in_jail = [False] * self.count
        self.tries = [0] * self.count
        self.broke = [False] * self.count
        self.owner, self.mortgaged = {}, set()
        self.houses = Counter()
        self.houses_left, self.hotels_left = 32, 12
        self.player = None
        self.round = 0
        for number, line in enumerate(self.lines[:-1], 1):
            self.where = f"строка {number} [{line.strip()}]"
            self.line(line)
        self.where = "конец партии"
        self.end_turn()
        self.finish(finish, worths)
        return self

    def line(self, line):
        if m := TURN.fullmatch(line):
            self.end_turn()
            self.start_turn(*m.groups())
        elif self.player is None:
            self.error("событие до первого хода")
        elif m := ROLL.fullmatch(line):
            self.roll(int(m[1]), int(m[2]), int(m[3]), m[4])
        elif m := DEBT.fullmatch(line):
            self.pay(int(m[1]), None if m[3] is None else int(m[3]))
        elif m := ACTION.fullmatch(line):
            self.action(m[1], m[2])
        elif line == "  отправляется в тюрьму":
            self.expect(self.must_go_to_jail, "в тюрьму без причины")
            self.must_go_to_jail = False
            self.pos[self.player] = JAIL
            self.in_jail[self.player] = True
            self.tries[self.player] = 0
            self.finished_rolling = True
            self.seen["попал в тюрьму"] += 1
        elif m := BROKE.fullmatch(line):
            self.bankrupt(int(m[1]))
        else:
            self.error("непонятная строка")

    # ---------- Ход ----------

    def start_turn(self, number, player, money, cell):
        number, player, money = int(number), int(player), int(money)
        # Чей сейчас ход: следующий по кругу, кто не банкрот.
        previous = -1 if self.player is None else self.player
        expected_round = max(self.round, 1)
        expected = previous + 1
        while expected >= self.count or self.broke[expected]:
            expected += 1
            if expected >= self.count:
                expected, expected_round = 0, expected_round + 1
        self.expect((number, player) == (expected_round, expected),
                    f"ждали круг {expected_round}, игрока {expected}")
        self.expect(money == self.cash[player],
                    f"денег должно быть {self.cash[player]}")
        self.expect(cell == BOARD[self.pos[player]],
                    f"должен стоять на {BOARD[self.pos[player]]}")
        self.cash[player] = money  # чтобы одна ошибка не тянула за собой все
        if cell in BOARD and cell != BOARD[self.pos[player]]:
            self.pos[player] = BOARD.index(cell)
        self.round, self.player = number, player
        self.rolls = 0
        self.may_roll = not self.in_jail[player]  # положен ли бросок
        self.jail_roll = False         # бросок на дубль в тюрьме
        self.third_fine = False        # штраф после третьей неудачи
        self.finished_rolling = False
        self.must_go_to_jail = False
        self.owed = None               # (сумма, кому), пока не объявлен
        self.for_sale = None           # свободная клетка, где стоит игрок
        self.jail_choice = self.in_jail[player]

    def end_turn(self):
        if self.player is None or self.broke[self.player]:
            return
        self.settled()
        self.expect(not self.may_roll, "не сделал положенный бросок")
        self.expect(not self.must_go_to_jail, "должен был попасть в тюрьму")
        self.expect(not self.jail_choice, "в тюрьме ничего не выбрал")
        self.expect(not self.jail_roll, "выбрал бросок, но не бросил")

    def settled(self):
        """К этому моменту все долги должны быть объявлены и закрыты."""
        if self.owed:
            self.error(f"не взяли платёж {self.owed[0]}$, получатель "
                       f"{'банк' if self.owed[1] is None else self.owed[1]}")
            self.owed = None
        self.expect(self.cash[self.player] >= 0,
                    f"продолжает игру с долгом {self.cash[self.player]}$")

    # ---------- Броски ----------

    def roll(self, total, first, second, target):
        me = self.player
        double = first == second
        self.dice[first] += 1
        self.dice[second] += 1
        self.expect(1 <= first <= 6 and 1 <= second <= 6
                    and first + second == total, "невозможные кубики")
        self.settled()
        self.for_sale = None

        if self.jail_roll:
            self.jail_roll = False
            if self.third_fine:
                self.expect(not double, "выпал дубль, штраф брать нельзя")
            elif not double:
                self.tries[me] += 1
                self.expect(self.tries[me] < 3,
                            "третья неудача: нужно заплатить 50$ и пойти")
                self.expect(target == "остаётся в тюрьме",
                            "вышел из тюрьмы без дубля")
                self.finished_rolling = True
                self.seen["неудачный бросок в тюрьме"] += 1
                if target == "остаётся в тюрьме":
                    return
            else:
                self.seen["вышел из тюрьмы дублем"] += 1
            self.in_jail[me] = False
            self.tries[me] = 0
            self.finished_rolling = True
        else:
            self.expect(self.may_roll, "лишний бросок")
            self.rolls += 1
            if double and self.rolls == 3:
                self.expect(target == "третий дубль",
                            "третий дубль: должен сесть в тюрьму")
                self.seen["третий дубль"] += 1
                self.may_roll = False
                self.must_go_to_jail = True
                if target == "третий дубль":
                    return
            self.may_roll = double and self.rolls < 3
            self.seen["дополнительный бросок за дубль"] += self.may_roll

        place = self.pos[me] + total
        if place >= 40:
            self.cash[me] += GO_BONUS
            self.seen["200$ за проход GO"] += 1
        self.pos[me] = place % 40
        cell = BOARD[self.pos[me]]
        self.expect(cell == target, f"должен попасть на {cell}")
        self.seen["перемещение"] += 1
        if cell == "Go To Jail":
            self.must_go_to_jail = True
            self.may_roll = False
        elif cell in ("Chance", "Community Chest"):
            self.seen["карточка (пустая)"] += 1
        elif cell in TAXES:
            self.owed = (TAXES[cell], None)
        elif cell in PRICE:
            if cell not in self.owner:
                self.for_sale = cell
            elif self.owner[cell] != me:
                if cell in self.mortgaged:
                    self.seen["заложенная клетка, ренты нет"] += 1
                else:
                    self.owed = (self.rent(cell, total), self.owner[cell])

    def rent(self, cell, total):
        owner = self.owner[cell]
        owned = sum(self.owner.get(n) == owner for n in group_of(cell))
        if cell in RAILROADS:
            self.seen[f"рента: железных дорог {owned}"] += 1
            return 25 * 2 ** (owned - 1)
        if cell in UTILITIES:
            self.seen[f"рента: коммунальных компаний {owned}"] += 1
            return total * (10 if owned == 2 else 4)
        houses = self.houses[cell]
        if houses:
            name = "отель" if houses == HOTEL else f"домов {houses}"
            self.seen[f"рента: {name}"] += 1
            return STREETS[cell][3 + houses]
        if owned == len(group_of(cell)):
            self.seen["рента: двойная за полную группу"] += 1
            return STREETS[cell][3] * 2
        self.seen["рента: обычная улица"] += 1
        return STREETS[cell][3]

    # ---------- Платежи ----------

    def pay(self, amount, receiver):
        me = self.player
        if self.owed is None and self.jail_roll and self.tries[me] == 2:
            self.owed = (FINE, None)  # третья неудача, бросок в логе ниже
            self.third_fine = True
            self.seen["штраф после третьей неудачи"] += 1
        if self.owed is None:
            self.error("платёж ни за что")
        else:
            self.expect((amount, receiver) == self.owed,
                        f"правильный платёж: {self.owed}")
        self.owed = None
        self.seen["платёж"] += 1
        # Списываем сразу. Минус на счёте = долг, который надо закрыть.
        self.creditor, self.amount = receiver, amount
        self.cash[me] -= amount
        if receiver is not None and 0 <= receiver < self.count:
            self.cash[receiver] += amount
        if self.cash[me] < 0:
            self.seen["денег на платёж не хватило"] += 1

    def buildings_value(self, player):
        return sum(self.houses[n] * STREETS[n][2] // 2
                   for n in STREETS if self.owner.get(n) == player)

    def bankrupt(self, player):
        me = self.player
        self.expect(player == me, "банкротом стал не тот игрок")
        self.expect(self.cash[me] < 0, "банкрот без долга")
        mine = [n for n in PRICE if self.owner.get(n) == me]
        can_raise = self.buildings_value(me) + sum(
            PRICE[n] // 2 for n in mine if n not in self.mortgaged)
        self.expect(self.cash[me] + can_raise < 0,
                    f"мог расплатиться: имущества на {can_raise}$")
        # Кредитор получает только то, что было, плюс деньги за постройки.
        if self.creditor is not None:
            self.cash[self.creditor] += self.cash[me] + self.buildings_value(me)
            self.seen["банкротство перед игроком"] += 1
        else:
            self.seen["банкротство перед банком"] += 1
        for name in mine:
            self.return_houses(name)
            if self.creditor is None:
                del self.owner[name]
                self.mortgaged.discard(name)
            else:
                self.owner[name] = self.creditor
        self.cash[me] = 0
        self.broke[me] = True

    def return_houses(self, name):
        if self.houses[name] == HOTEL:
            self.hotels_left += 1
        else:
            self.houses_left += self.houses[name]
        self.houses[name] = 0

    # ---------- Решения игрока ----------

    def action(self, kind, name):
        me = self.player
        if name is None:
            return self.common_action(kind)
        if not self.expect(name in PRICE, "нет такой клетки"):
            return
        if not self.expect(self.owner.get(name) == me, "клетка чужая"):
            return
        if self.owed:
            self.settled()
        in_debt = self.cash[me] < 0
        if in_debt:
            self.expect(kind in ("sell", "mortgage"),
                        "сначала нужно закрыть долг")
        elif self.may_roll or self.jail_choice:
            # До броска можно только собирать деньги на покупку или штраф.
            self.expect(kind in ("sell", "mortgage")
                        and (self.for_sale or self.jail_choice),
                        "управление до окончания бросков")
        group = group_of(name)
        levels = [self.houses[n] for n in group]
        if kind == "mortgage":
            self.expect(name not in self.mortgaged, "уже заложена")
            self.expect(not any(levels), "залог, когда в группе есть дома")
            self.mortgaged.add(name)
            self.cash[me] += PRICE[name] // 2
        elif kind == "unmortgage":
            self.expect(name in self.mortgaged, "не заложена")
            self.mortgaged.discard(name)
            self.cash[me] -= unmortgage_cost(name)
        elif kind == "build":
            self.build(me, name, group, levels)
        elif kind == "sell":
            self.sell(me, name, group, levels)
        else:
            self.error("неизвестное действие")
        self.seen[kind] += 1
        if not in_debt:
            self.expect(self.cash[me] >= 0, "не хватает денег на действие")

    def common_action(self, kind):
        me = self.player
        self.settled()
        if kind == "buy":
            name = self.for_sale
            if not self.expect(name is not None, "тут нечего покупать"):
                return
            self.expect(self.cash[me] >= PRICE[name], "не хватает на покупку")
            self.cash[me] -= PRICE[name]
            self.owner[name] = me
            self.for_sale = None
        elif kind in ("pay_jail", "roll"):
            self.expect(self.jail_choice, "игрок не в тюрьме")
            self.jail_choice = False
            if kind == "roll":
                self.jail_roll = True
            else:
                self.expect(self.cash[me] >= FINE, "не хватает на штраф")
                self.owed = (FINE, None)
                self.in_jail[me] = False
                self.tries[me] = 0
                self.may_roll = True
        else:
            self.error("неизвестное действие")
        self.seen[kind] += 1

    def build(self, me, name, group, levels):
        if not self.expect(name in STREETS, "тут не строят"):
            return
        level = self.houses[name]
        self.expect(all(self.owner.get(n) == me for n in group),
                    "стройка без полной группы")
        self.expect(not any(n in self.mortgaged for n in group),
                    "стройка, когда в группе есть залог")
        self.expect(level == min(levels), "неравномерная стройка")
        self.expect(level < HOTEL, "тут уже отель")
        self.cash[me] -= STREETS[name][2]
        self.houses[name] += 1
        if level == 4:
            self.expect(self.hotels_left > 0, "в банке нет отелей")
            self.hotels_left -= 1
            self.houses_left += 4
            self.seen["построен отель"] += 1
        else:
            self.expect(self.houses_left > 0, "в банке нет домов")
            self.houses_left -= 1
        self.seen["дома в банке закончились"] += self.houses_left == 0

    def sell(self, me, name, group, levels):
        if not self.expect(name in STREETS and self.houses[name] > 0,
                           "нет построек на продажу"):
            return
        half = STREETS[name][2] // 2
        if self.houses[name] == HOTEL and self.houses_left < 4:
            # README: отель не на что менять, продаётся вся группа.
            self.cash[me] += half * sum(levels)
            for other in group:
                self.return_houses(other)
            self.seen["отель не на что менять, продана группа"] += 1
            return
        self.expect(self.houses[name] == max(levels), "неравномерная продажа")
        if self.houses[name] == HOTEL:
            self.hotels_left += 1
            self.houses_left -= 4
            self.seen["отель разменян на дома"] += 1
        else:
            self.houses_left += 1
        self.houses[name] -= 1
        self.cash[me] += half

    # ---------- Итог ----------

    def finish(self, finish, worths):
        alive = [i for i in range(self.count) if not self.broke[i]]
        real = []
        for i in range(self.count):
            mine = [n for n in PRICE if self.owner.get(n) == i]
            real.append(self.cash[i] + sum(
                PRICE[n] // (2 if n in self.mortgaged else 1)
                + (self.houses[n] * STREETS[n][2] if n in STREETS else 0)
                for n in mine))
        self.expect(real == worths, f"капиталы должны быть {real}")
        if len(alive) == 1:
            reason, winner = "bankruptcy", str(alive[0])
        else:
            reason = "round_limit"
            best = max(real)
            winner = str(real.index(best)) if real.count(best) == 1 else "None"
            self.expect(self.round == self.max_rounds,
                        f"закончили на круге {self.round}, а живых {len(alive)}")
        self.expect((finish[1], finish[2]) == (reason, winner),
                    f"должно быть {reason}, победитель {winner}")
        self.seen[f"конец: {reason}"] += 1


def main():
    paths = sys.argv[1:]
    logs = [(p, open(p, encoding="utf-8")) for p in paths] or [("лог", sys.stdin)]
    failed = False
    for name, lines in logs:
        judge = Judge(lines).run()
        print(f"{name}: нарушений {len(judge.errors)}")
        for error in judge.errors[:20]:
            print("  " + error)
        failed |= bool(judge.errors)
    sys.exit(failed)


if __name__ == "__main__":
    main()
