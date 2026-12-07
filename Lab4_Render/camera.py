import math


# Камера с перспективной проекцией. Положение задаётся точкой position,
# камера смотрит в точку target, вектор up задаёт, где у кадра верх.
class Camera:
    def __init__(self, position, target, up, fov_y_degrees):
        self.position = tuple(float(v) for v in position)
        forward = _normalize(
            target[0] - position[0],
            target[1] - position[1],
            target[2] - position[2],
        )
        # Правая ось — произведение направления взгляда на вектор «вверх».
        self._right = _normalize(*_cross(forward, up))
        # Истинный «вверх» камеры, перпендикулярный взгляду и правой оси.
        self._up = _cross(self._right, forward)
        self._forward = forward
        if not 0.0 < fov_y_degrees < 180.0:
            raise ValueError("Угол обзора должен лежать между 0 и 180 градусами")
        self._tan_half_fov = math.tan(math.radians(fov_y_degrees) / 2.0)

    # Переводит точку из мировых координат в систему координат камеры.
    # Ось X камеры направлена вправо, Y — вверх, Z — вперёд по лучу
    # взгляда, поэтому перед камерой лежат точки с положительным z.
    def to_camera(self, point):
        dx = point.x - self.position[0]
        dy = point.y - self.position[1]
        dz = point.z - self.position[2]
        return (
            dx * self._right[0] + dy * self._right[1] + dz * self._right[2],
            dx * self._up[0] + dy * self._up[1] + dz * self._up[2],
            dx * self._forward[0] + dy * self._forward[1] + dz * self._forward[2],
        )

    # Вращает вектор (без переноса) в систему координат камеры.
    # Так переводятся нормали и направление света: у них нет положения.
    def rotate_vector(self, vector):
        return (
            vector[0] * self._right[0] + vector[1] * self._right[1] + vector[2] * self._right[2],
            vector[0] * self._up[0] + vector[1] * self._up[1] + vector[2] * self._up[2],
            vector[0] * self._forward[0] + vector[1] * self._forward[1] + vector[2] * self._forward[2],
        )

    # Проецирует точку системы камеры на экран. Возвращает координаты
    # пикселя (sx, sy) и глубину depth — расстояние вдоль луча взгляда.
    # Ось Y экрана направлена вниз, как принято в файлах изображений.
    def project(self, camera_point, width, height):
        x, y, z_forward = camera_point
        depth = z_forward
        if depth <= 0.0:
            return None
        aspect = width / height
        # Нормированные координаты от -1 до 1 относительно центра кадра.
        ndc_x = (x / depth) / (self._tan_half_fov * aspect)
        ndc_y = (y / depth) / self._tan_half_fov
        sx = (ndc_x + 1.0) * 0.5 * width
        sy = (1.0 - ndc_y) * 0.5 * height
        return sx, sy, depth


def _cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _normalize(x, y, z):
    length = math.sqrt(x * x + y * y + z * z)
    if length == 0.0:
        raise ValueError("Нулевой вектор нельзя нормализовать")
    return (x / length, y / length, z / length)
