import math


# Одна точка в пространстве, три координаты float64.
class Point:
    __slots__ = ("x", "y", "z")

    def __init__(self, x, y, z):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)

    def as_tuple(self):
        return self.x, self.y, self.z


# Многоугольник хранит не сами точки, а их номера в сетке. Так общая
# вершина записывается один раз, а не по разу на каждый соседний полигон.
class Polygon:
    __slots__ = ("indices",)

    def __init__(self, indices):
        indices = tuple(int(i) for i in indices)
        if len(indices) < 3:
            raise ValueError("В полигоне должно быть минимум три вершины")
        self.indices = indices


class Mesh:
    def __init__(self):
        self.points = []
        self.polygons = []

    # Возвращает номер добавленной точки, он нужен для построения полигонов.
    def add_point(self, point):
        self.points.append(point)
        return len(self.points) - 1

    def add_polygon(self, polygon):
        count = len(self.points)
        for index in polygon.indices:
            if not 0 <= index < count:
                raise ValueError(f"Полигон ссылается на несуществующую точку {index}")
        self.polygons.append(polygon)

    # Наибольшая разница координат между двумя сетками. Нужна, чтобы
    # проверить, что запись в файл и чтение обратно ничего не исказили.
    def max_deviation(self, other):
        if len(self.points) != len(other.points) or len(self.polygons) != len(other.polygons):
            raise ValueError("Количество точек или полигонов не совпадает")
        for mine, theirs in zip(self.polygons, other.polygons):
            if mine.indices != theirs.indices:
                raise ValueError("Состав полигонов не совпадает")
        worst = 0.0
        for a, b in zip(self.points, other.points):
            worst = max(worst, abs(a.x - b.x), abs(a.y - b.y), abs(a.z - b.z))
        return worst


# Нормаль в каждой вершине, усреднённая по соседним полигонам.
# Нужна только для освещения в окне.
def compute_vertex_normals(mesh):
    sums = [[0.0, 0.0, 0.0] for _ in mesh.points]
    for polygon in mesh.polygons:
        nx, ny, nz = _polygon_normal(mesh.points, polygon)
        # Длина этого вектора пропорциональна площади полигона, поэтому
        # крупные полигоны влияют на вершину сильнее мелких. Это как раз то, что нужно.
        for index in polygon.indices:
            total = sums[index]
            total[0] += nx
            total[1] += ny
            total[2] += nz
    normals = []
    for x, y, z in sums:
        length = math.sqrt(x * x + y * y + z * z)
        # Вершина без полигонов (одиночная точка) получает нормаль вверх.
        normals.append((0.0, 0.0, 1.0) if length == 0.0 else (x / length, y / length, z / length))
    return normals


# Нормаль по методу Ньюэлла. Работает для любого плоского многоугольника,
# не только для треугольника. Вершины против часовой стрелки дают нормаль
# в сторону наблюдателя.
def _polygon_normal(points, polygon):
    corners = [points[i] for i in polygon.indices]
    nx = ny = nz = 0.0
    for k, current in enumerate(corners):
        following = corners[(k + 1) % len(corners)]
        nx += (current.y - following.y) * (current.z + following.z)
        ny += (current.z - following.z) * (current.x + following.x)
        nz += (current.x - following.x) * (current.y + following.y)
    return nx, ny, nz