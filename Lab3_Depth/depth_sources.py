import os
import struct
from abc import ABC, abstractmethod

import numpy as np

from depth_map import RawDepthBuffer


# Общий вид любого источника. Остальная программа знает только про эти два
# метода, поэтому новый источник (например, поток со стереокамеры) можно
# добавить, не трогая остальной код.
class DepthSource(ABC):
    # Только достаёт данные и отдаёт их как есть. Никакой обработки.
    @abstractmethod
    def read(self):
        pass

    # Короткое описание для вывода в консоль.
    @abstractmethod
    def describe(self):
        pass


# Бинарный .dat: два double (Height, Width), дальше Width*Height double.
class DatFileSource(DepthSource):
    HEADER_SIZE = 16
    VALUE_SIZE = 8

    def __init__(self, path):
        self._path = path

    def read(self):
        with open(self._path, "rb") as file:
            header = file.read(self.HEADER_SIZE)
            if len(header) < self.HEADER_SIZE:
                raise ValueError("Файл короче заголовка из двух double")
            # Порядок байт считаем little-endian, как на обычном ПК.
            height, width = struct.unpack("<dd", header)
            body = file.read()
        if len(body) % self.VALUE_SIZE != 0:
            raise ValueError("Размер данных не кратен 8 байтам, файл повреждён")
        # Количество значений тут не сверяем с Height*Width: это уже
        # задача карты глубины, а не чтения.
        values = np.frombuffer(body, dtype="<f8")
        return RawDepthBuffer(height, width, values)

    def describe(self):
        return f"бинарный файл {os.path.basename(self._path)}"


# Массив numpy, сохранённый через np.save. Пример второго формата.
class NpyFileSource(DepthSource):
    def __init__(self, path):
        self._path = path

    def read(self):
        array = np.load(self._path, allow_pickle=False)
        if array.ndim != 2:
            raise ValueError("В .npy ожидается двумерный массив")
        return RawDepthBuffer(array.shape[0], array.shape[1], array)

    def describe(self):
        return f"файл numpy {os.path.basename(self._path)}"


# Карта, уже лежащая в памяти. Файл не нужен вообще.
class MemorySource(DepthSource):
    def __init__(self, buffer):
        self._buffer = buffer

    def read(self):
        return self._buffer

    def describe(self):
        return "структура в памяти"