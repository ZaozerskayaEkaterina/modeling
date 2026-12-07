from abc import ABC, abstractmethod

from depth_map import DepthMap
from geometry import Mesh, Point, Polygon


# Любой способ превратить карту глубины в сетку. Сейчас есть сеточный,
# позже можно добавить другой, например с упрощением числа полигонов.
class MeshBuilder(ABC):
    @abstractmethod
    def build(self, depth_map):
        pass


# Каждый пиксель, который не фон, становится точкой. Каждые четыре
# соседних пикселя образуют клетку, а клетка даёт два треугольника.
class GridMeshBuilder(MeshBuilder):
    def __init__(self, pixel_step=1.0, depth_scale=1.0):
        if pixel_step <= 0:
            raise ValueError("Шаг между пикселями должен быть положительным")
        self._pixel_step = float(pixel_step)
        self._depth_scale = float(depth_scale)

    def build(self, depth_map):
        mesh = Mesh()
        index_grid = self._add_points(mesh, depth_map.rows())
        self._add_polygons(mesh, index_grid)
        return mesh

    # Создаёт точки и запоминает, под каким номером лежит точка каждого
    # пикселя. У фона номера нет, вместо него None.
    def _add_points(self, mesh, rows):
        height = len(rows)
        index_grid = []
        for row_number, row in enumerate(rows):
            # В изображении первая строка сверху, а в пространстве ось Y
            # направлена вверх, поэтому строки переворачиваем.
            y = (height - 1 - row_number) * self._pixel_step
            indices = []
            for column_number, depth in enumerate(row):
                if DepthMap.is_background(depth):
                    indices.append(None)
                else:
                    point = Point(column_number * self._pixel_step, y, depth * self._depth_scale)
                    indices.append(mesh.add_point(point))
            index_grid.append(indices)
        return index_grid

    def _add_polygons(self, mesh, index_grid):
        for row_number in range(len(index_grid) - 1):
            upper = index_grid[row_number]
            lower = index_grid[row_number + 1]
            for column_number in range(len(upper) - 1):
                top_left = upper[column_number]
                top_right = upper[column_number + 1]
                bottom_left = lower[column_number]
                bottom_right = lower[column_number + 1]
                # Если хотя бы один угол клетки фон, клетку пропускаем,
                # иначе между объектом и фоном появилась бы лишняя «плёнка».
                if None in (top_left, top_right, bottom_left, bottom_right):
                    continue
                # Обход против часовой стрелки, если смотреть спереди.
                # От этого зависит, в какую сторону смотрит нормаль.
                mesh.add_polygon(Polygon((bottom_left, bottom_right, top_right)))
                mesh.add_polygon(Polygon((bottom_left, top_right, top_left)))