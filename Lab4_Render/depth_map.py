import math

import numpy as np


# Посылка от источника данных: размеры и плоский набор значений в том же
# порядке, в каком они лежат в файле (строка за строкой). Здесь нет ни
# проверок, ни пересчётов. Класс только переносит данные от источника к карте.
class RawDepthBuffer:
    def __init__(self, height, width, values):
        self.height = height
        self.width = width
        self.values = values


# Карта глубины, с которой дальше работает вся программа. Хранит значения
# в float64 (8 байт), поэтому ступенек от округления не появляется.
class DepthMap:
    # Ноль в карте означает, что в этой точке ничего нет (фон).
    BACKGROUND = 0.0

    def __init__(self, grid):
        # Копируем, чтобы чужой массив нельзя было испортить снаружи.
        grid = np.array(grid, dtype=np.float64)
        if grid.ndim != 2 or grid.size == 0:
            raise ValueError("Карта глубины должна быть непустой двумерной таблицей")
        if not np.all(np.isfinite(grid)):
            raise ValueError("В карте глубины есть NaN или бесконечность")
        self._grid = grid
        self.height, self.width = grid.shape

    # Здесь заканчивается чтение и начинается обработка: из сырой посылки
    # получаем настоящую карту.
    @classmethod
    def from_buffer(cls, buffer):
        height = cls._size_from_number(buffer.height, "Height")
        width = cls._size_from_number(buffer.width, "Width")
        # Если значения пришли во float32, расширение до float64 ничего не теряет.
        flat = np.array(buffer.values, dtype=np.float64).ravel()
        if flat.size != height * width:
            raise ValueError(
                f"Заявлено {height} x {width} = {height * width} значений, "
                f"а получено {flat.size}"
            )
        return cls(flat.reshape(height, width))

    # В файле размеры лежат как double, поэтому 480.0 нужно превратить
    # в целое 480 и заодно убедиться, что там не мусор вроде 480.5 или -3.
    @staticmethod
    def _size_from_number(number, name):
        number = float(number)
        if not math.isfinite(number) or number != int(number) or number <= 0:
            raise ValueError(f"{name} должно быть целым положительным числом, получено {number}")
        return int(number)

    @classmethod
    def is_background(cls, value):
        return value == cls.BACKGROUND

    # Строки карты как обычные списки float. Перебирать их в цикле заметно
    # быстрее, чем обращаться к элементам numpy по одному.
    def rows(self):
        return self._grid.tolist()

    def to_array(self):
        return self._grid.copy()

    def valid_count(self):
        return int(np.count_nonzero(self._grid != self.BACKGROUND))

    # Наименьшая и наибольшая глубина среди точек, которые не фон.
    def depth_range(self):
        mask = self._grid != self.BACKGROUND
        if not mask.any():
            return None
        values = self._grid[mask]
        return float(values.min()), float(values.max())