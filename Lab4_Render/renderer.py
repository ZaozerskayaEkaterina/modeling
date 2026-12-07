import math

from geometry import compute_vertex_normals
from reflections import Light


# Программный растеризатор: рисует сетку в буфер пикселей с z-буфером,
# без видеокарты и сторонних библиотек. Освещение считается в каждом
# пикселе по интерполированной нормали (затенение Фонга), поэтому
# видимой границы между треугольниками нет.
class Renderer:
    # Ближе этого расстояния к камере треугольники не рисуются.
    NEAR_PLANE = 1e-3

    def __init__(self, width, height, camera, light, model, background=(0.12, 0.14, 0.18)):
        self._width = width
        self._height = height
        self._camera = camera
        self._light = light
        self._model = model
        self._background = tuple(background)

    # Возвращает список строк изображения; каждая строка — список
    # кортежей (r, g, b) со значениями от 0 до 255.
    def render(self, mesh):
        pixels = [
            [self._background] * self._width for _ in range(self._height)
        ]
        depth_buffer = [math.inf] * (self._width * self._height)
        vertices = self._prepare_vertices(mesh)
        for polygon in mesh.polygons:
            self._draw_polygon(polygon, vertices, pixels, depth_buffer)
        return [
            [(int(min(1.0, r) * 255), int(min(1.0, g) * 255), int(min(1.0, b) * 255))
             for r, g, b in row]
            for row in pixels
        ]

    # Переводит вершины в систему камеры и проецирует на экран.
    # Для каждой вершины запоминает экранные координаты, глубину,
    # нормаль и положение в системе камеры: нормаль и положение
    # интерполируются по пикселям. Направление света поворачивается
    # тем же поворотом, поэтому освещение считается в системе камеры.
    def _prepare_vertices(self, mesh):
        normals = compute_vertex_normals(mesh)
        light = self._light
        light_dir = self._camera.rotate_vector(light.direction)
        self._camera_light = Light(light_dir, light.color, light.intensity, light.ambient)
        vertices = []
        for point, normal in zip(mesh.points, normals):
            camera_point = self._camera.to_camera(point)
            projected = self._camera.project(camera_point, self._width, self._height)
            if projected is None:
                vertices.append(None)
                continue
            sx, sy, depth = projected
            nx, ny, nz = self._camera.rotate_vector(normal)
            vertices.append((sx, sy, depth, nx, ny, nz, *camera_point))
        return vertices

    def _draw_polygon(self, polygon, vertices, pixels, depth_buffer):
        corners = [vertices[i] for i in polygon.indices]
        if any(corner is None for corner in corners):
            return
        # Треугольник, задевший ближнюю плоскость, не рисуем целиком:
        # корректное отсечение усложнило бы программу, а при камере
        # вне объекта таких треугольников всё равно не возникает.
        if any(corner[2] < self.NEAR_PLANE for corner in corners):
            return
        # Любой многоугольник разбивается веером на треугольники.
        # Все грани модели треугольные, но так код не привязан к этому.
        for k in range(1, len(corners) - 1):
            self._draw_triangle(corners[0], corners[k], corners[k + 1],
                                pixels, depth_buffer)

    def _draw_triangle(self, a, b, c, pixels, depth_buffer):
        # Удвоенная площадь треугольника на экране. Нулевая площадь —
        # вырожденный треугольник или вид с ребра, рисовать нечего.
        area = _edge(a, b, c)
        if abs(area) < 1e-9:
            return
        left = max(0, int(math.floor(min(a[0], b[0], c[0]))))
        right = min(self._width - 1, int(math.ceil(max(a[0], b[0], c[0]))))
        top = max(0, int(math.floor(min(a[1], b[1], c[1]))))
        bottom = min(self._height - 1, int(math.ceil(max(a[1], b[1], c[1]))))
        if left > right or top > bottom:
            return
        camera_light = self._camera_light
        shade = self._model.shade
        background = self._background
        # Перспективно-корректная интерполяция: величины в вершинах
        # делятся на глубину, а в пикселе умножаются обратно. Без этого
        # освещение заметно «ломается» на стыках треугольников.
        inv_a = 1.0 / a[2]
        inv_b = 1.0 / b[2]
        inv_c = 1.0 / c[2]
        width = self._width
        for py in range(top, bottom + 1):
            row = pixels[py]
            for px in range(left, right + 1):
                point = (px + 0.5, py + 0.5)
                w0 = _edge(b, c, point) / area
                if w0 < 0.0:
                    continue
                w1 = _edge(c, a, point) / area
                if w1 < 0.0:
                    continue
                w2 = 1.0 - w0 - w1
                if w2 < 0.0:
                    continue
                inv_depth = w0 * inv_a + w1 * inv_b + w2 * inv_c
                if inv_depth <= 0.0:
                    continue
                depth = 1.0 / inv_depth
                index = py * width + px
                if depth >= depth_buffer[index]:
                    continue
                row[px] = self._shade_pixel(
                    (w0, w1, w2), (a, b, c), (inv_a, inv_b, inv_c),
                    depth, camera_light, shade, background
                )
                depth_buffer[index] = depth

    # Освещение одного пикселя: интерполирует нормаль и положение точки
    # в системе камеры, затем вызывает выбранную модель отражения.
    def _shade_pixel(self, weights, corners, inv_depths, depth,
                     camera_light, shade, background):
        w0, w1, w2 = weights
        a, b, c = corners
        ia, ib, ic = inv_depths
        # Нормаль в пикселе (перспективно-корректная интерполяция).
        nx = (w0 * a[3] * ia + w1 * b[3] * ib + w2 * c[3] * ic) * depth
        ny = (w0 * a[4] * ia + w1 * b[4] * ib + w2 * c[4] * ic) * depth
        nz = (w0 * a[5] * ia + w1 * b[5] * ib + w2 * c[5] * ic) * depth
        length = math.sqrt(nx * nx + ny * ny + nz * nz)
        if length == 0.0:
            return background
        normal = (nx / length, ny / length, nz / length)
        # Положение точки в системе камеры нужно для вектора к наблюдателю.
        px = (w0 * a[6] * ia + w1 * b[6] * ib + w2 * c[6] * ic) * depth
        py = (w0 * a[7] * ia + w1 * b[7] * ib + w2 * c[7] * ic) * depth
        # Камера находится в начале координат своей системы, поэтому
        # вектор к наблюдателю — это минус положение точки.
        vx, vy, vz = -px, -py, -depth
        vlength = math.sqrt(vx * vx + vy * vy + vz * vz)
        view_dir = (vx / vlength, vy / vlength, vz / vlength)
        # Если поверхность повернута к камере обратной стороной,
        # нормаль переворачиваем: оболочка освещается с двух сторон.
        if (normal[0] * view_dir[0] + normal[1] * view_dir[1]
                + normal[2] * view_dir[2]) < 0.0:
            normal = (-normal[0], -normal[1], -normal[2])
        return shade(normal, view_dir, camera_light)


# Удвоенная площадь треугольника a-b-p со знаком. По знаку понятно,
# с какой стороны от ребра лежит точка; точка внутри треугольника,
# если все три такие величины одного знака.
def _edge(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
