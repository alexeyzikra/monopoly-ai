"""Полносвязная нейросеть на NumPy. О Монополии ничего не знает."""

import numpy as np


class Network:
    """Слои вида x @ W + b, между ними ReLU.

    weights -- список матриц, форма каждой (входов, выходов)
    biases  -- список векторов, форма каждого (выходов,)
    """

    def __init__(self, weights, biases):
        self.weights = [np.asarray(w, dtype=np.float32) for w in weights]
        self.biases = [np.asarray(b, dtype=np.float32) for b in biases]
        self._check()

    @classmethod
    def random(cls, sizes, seed=None):
        """Новая сеть со случайными весами, например sizes=(232, 64, 32, 104)."""
        rng = np.random.default_rng(seed)
        weights, biases = [], []
        for inputs, outputs in zip(sizes[:-1], sizes[1:]):
            # Инициализация Хе: такой разброс не даёт числам расти или
            # затухать от слоя к слою, когда между слоями стоит ReLU.
            scale = np.sqrt(2 / inputs)
            weights.append(rng.normal(0, scale, size=(inputs, outputs)))
            biases.append(np.zeros(outputs))
        return cls(weights, biases)

    @property
    def sizes(self):
        """Размеры слоёв, например (232, 64, 32, 104)."""
        return (self.weights[0].shape[0], *(w.shape[1] for w in self.weights))

    def forward(self, x):
        """Вход (входов,) -> оценки (выходов,)."""
        for w, b in zip(self.weights[:-1], self.biases[:-1]):
            x = np.maximum(x @ w + b, 0)  # ReLU
        # После последнего слоя ReLU нет: оценки могут быть отрицательными.
        return x @ self.weights[-1] + self.biases[-1]

    def save(self, path):
        """Записать веса в файл точно по адресу path (обычно *.npz)."""
        arrays = {}
        for i, (w, b) in enumerate(zip(self.weights, self.biases)):
            arrays[f"w{i}"] = w
            arrays[f"b{i}"] = b
        # Открываем файл сами: иначе np.savez допишет .npz к имени без него,
        # и load() с тем же путём файл не найдёт.
        with open(path, "wb") as file:
            np.savez(file, **arrays)

    @classmethod
    def load(cls, path):
        """Прочитать сеть, записанную через save()."""
        with np.load(path, allow_pickle=False) as data:
            count = len(data.files) // 2
            weights = [data[f"w{i}"] for i in range(count)]
            biases = [data[f"b{i}"] for i in range(count)]
        return cls(weights, biases)

    def _check(self):
        """Неверные веса должны дать ошибку сразу, а не странную игру потом."""
        if not self.weights or len(self.weights) != len(self.biases):
            raise ValueError("Нужно поровну матриц весов и сдвигов, хотя бы по одной")
        for i, (w, b) in enumerate(zip(self.weights, self.biases)):
            if w.ndim != 2 or b.shape != (w.shape[1],):
                raise ValueError(f"Слой {i}: не подходят формы {w.shape} и {b.shape}")
            if i > 0 and self.weights[i - 1].shape[1] != w.shape[0]:
                raise ValueError(f"Слой {i} не стыкуется с предыдущим")
            if not (np.isfinite(w).all() and np.isfinite(b).all()):
                raise ValueError(f"Слой {i}: в весах есть NaN или бесконечность")
