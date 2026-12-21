"""Игрок, за которого решает нейросеть: связывает encoder, network и движок."""

from ai.encoder import INPUT_SIZE, encode
from ai.network import Network
from monopoly.actions import NUM_ACTIONS
from monopoly.players import Player

LAYER_SIZES = (INPUT_SIZE, 64, 32, NUM_ACTIONS)


def random_network(seed=None):
    """Необученная сеть подходящего для Монополии размера."""
    return Network.random(LAYER_SIZES, seed)


class NetPlayer(Player):
    """Выбирает разрешённое действие с самой высокой оценкой сети."""

    def __init__(self, network):
        inputs, outputs = network.sizes[0], network.sizes[-1]
        if (inputs, outputs) != (INPUT_SIZE, NUM_ACTIONS):
            raise ValueError(f"Нужна сеть {INPUT_SIZE} -> {NUM_ACTIONS}, "
                             f"а не {inputs} -> {outputs}")
        self.network = network

    def decide(self, state, legal_actions):
        scores = self.network.forward(encode(state))
        return best_legal(scores, legal_actions)


def best_legal(scores, legal_actions):
    """Разрешённое действие с наибольшей оценкой, при равенстве первое."""
    # scores[legal_actions] -- оценки только разрешённых действий. argmax даёт
    # место в этом коротком списке, поэтому его нужно перевести в номер действия.
    return legal_actions[scores[legal_actions].argmax()]
