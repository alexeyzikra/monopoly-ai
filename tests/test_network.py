"""Сеть: вычисление, повторяемость, сохранение."""

import numpy as np
import pytest

from ai.network import Network


def test_forward_matches_hand_calculation():
    net = Network(
        weights=[[[1, -1], [2, 1]], [[1, -1], [1, 1]]],
        biases=[[0, 1], [0.5, -10]],
    )
    # Слой 1: [1*1 + 2*2, 1*(-1) + 2*1] + [0, 1] = [5, 2], ReLU не меняет.
    # Слой 2: [5 + 2, -5 + 2] + [0.5, -10] = [7.5, -13], минус сохраняется.
    assert net.forward(np.array([1.0, 2.0])).tolist() == [7.5, -13]
    # Слой 1: [-3, 1], после ReLU [0, 1]. Слой 2: [1, 1] + [0.5, -10].
    assert net.forward(np.array([-1.0, -1.0])).tolist() == [1.5, -9]


def test_random_network_shapes_and_seed():
    net = Network.random((232, 64, 32, 104), seed=1)
    assert net.sizes == (232, 64, 32, 104)
    assert [w.shape for w in net.weights] == [(232, 64), (64, 32), (32, 104)]
    x = np.ones(232, dtype=np.float32)
    scores = net.forward(x)
    assert scores.shape == (104,) and scores.dtype == np.float32
    same = Network.random((232, 64, 32, 104), seed=1).forward(x)
    other = Network.random((232, 64, 32, 104), seed=2).forward(x)
    np.testing.assert_array_equal(scores, same)
    assert not np.array_equal(scores, other)


@pytest.mark.parametrize("name", ["net.npz", "net"])
def test_save_and_load(tmp_path, name):
    net = Network.random((5, 4, 3), seed=1)
    net.biases[0][:] = [1, 2, 3, 4]  # нулевые сдвиги не заметили бы потерю
    net.save(tmp_path / name)
    loaded = Network.load(tmp_path / name)
    assert loaded.sizes == net.sizes
    for old, new in zip(net.weights + net.biases, loaded.weights + loaded.biases):
        np.testing.assert_array_equal(old, new)
        assert new.dtype == np.float32


@pytest.mark.parametrize("weights, biases", [
    ([], []),
    ([np.ones((2, 3))], []),
    ([np.ones((2, 3))], [np.ones(2)]),
    ([np.ones((2, 3)), np.ones((4, 1))], [np.ones(3), np.ones(1)]),
    ([np.full((2, 3), np.nan)], [np.ones(3)]),
])
def test_bad_weights_are_rejected(weights, biases):
    with pytest.raises(ValueError):
        Network(weights, biases)
