import math
from abc import ABC, abstractmethod


# Направленный источник света: лучи параллельны и имеют одинаковую
# интенсивность. direction — единичный вектор, направленный ИЗ точки
# поверхности К источнику света (как вектор L в литературе).
class Light:
    def __init__(self, direction, color, intensity, ambient):
        self.direction = _normalized(direction)
        self.color = tuple(color)
        self.intensity = float(intensity)
        self.ambient = float(ambient)


# Общий вид модели отражения. Метод shade получает в точке поверхности
# единичную нормаль N, единичный вектор к наблюдателю V и источник света,
# а возвращает цвет точки (r, g, b) в диапазоне примерно от 0 до 1.
class ReflectionModel(ABC):
    name = "модель"

    @abstractmethod
    def shade(self, normal, view_dir, light):
        pass

    # Фоновая (ambient) составляющая одинакова для всех моделей: она не
    # зависит от направления света и просто слегка подсвечивает тени.
    def _ambient(self, light):
        return tuple(channel * light.ambient for channel in self.albedo)

    # Произведение цвета материала на цвет и интенсивность источника.
    def _lit_color(self, light):
        return tuple(
            a * c * light.intensity for a, c in zip(self.albedo, light.color)
        )


# Модель Ламберта: идеально матовая поверхность. Свет рассеивается
# равномерно во все стороны, яркость зависит только от косинуса угла
# между нормалью и направлением на источник: I = kd * (N . L).
class LambertModel(ReflectionModel):
    name = "Ламберта"

    def __init__(self, albedo):
        self.albedo = tuple(albedo)

    def shade(self, normal, view_dir, light):
        base = self._ambient(light)
        cosine = _dot(normal, light.direction)
        if cosine <= 0.0:
            return base
        lit = self._lit_color(light)
        return tuple(b + c * cosine for b, c in zip(base, lit))


# Модель Фонга: к диффузной составляющей Ламберта добавляется блик.
# Блик тем концентрированнее, чем больше показатель shininess:
# I = kd * (N . L) + ks * (R . V)^n, где R — отражённый вектор света.
class PhongModel(ReflectionModel):
    name = "Фонга"

    def __init__(self, albedo, shininess, specular):
        self.albedo = tuple(albedo)
        self.shininess = float(shininess)
        self.specular = float(specular)

    def shade(self, normal, view_dir, light):
        base = self._ambient(light)
        cosine = _dot(normal, light.direction)
        if cosine <= 0.0:
            return base
        lit = self._lit_color(light)
        # Отражённый вектор R = 2 * N * (N . L) - L.
        rx = 2.0 * cosine * normal[0] - light.direction[0]
        ry = 2.0 * cosine * normal[1] - light.direction[1]
        rz = 2.0 * cosine * normal[2] - light.direction[2]
        # Блик белый (цвета источника), а не цвета материала.
        highlight = self.specular * max(0.0, _dot((rx, ry, rz), view_dir)) ** self.shininess
        return tuple(
            b + c * cosine + h * lc * light.intensity
            for b, c, h, lc in zip(base, lit, (highlight,) * 3, light.color)
        )


# Модель Орена-Найара: обобщение модели Ламберта для шероховатых
# поверхностей. Поверхность считается набором микрограней Ламберта,
# уклон которых задаётся среднеквадратичной шероховатостью sigma.
# I = kd * cos(ti) * (A + B * max(0, cos(fi - fr)) * sin(a) * tan(b)),
# A = 1 - 0.5*s^2/(s^2 + 0.33), B = 0.45*s^2/(s^2 + 0.33),
# a = max(ti, tr), b = min(ti, tr).
class OrenNayarModel(ReflectionModel):
    name = "Орена-Найара"

    def __init__(self, albedo, roughness):
        self.albedo = tuple(albedo)
        sigma = float(roughness)
        sigma2 = sigma * sigma
        self._a = 1.0 - 0.5 * sigma2 / (sigma2 + 0.33)
        self._b = 0.45 * sigma2 / (sigma2 + 0.33)

    def shade(self, normal, view_dir, light):
        base = self._ambient(light)
        cos_i = _dot(normal, light.direction)
        if cos_i <= 0.0:
            return base
        cos_r = _dot(normal, view_dir)
        if cos_r <= 0.0:
            return base
        sin_i = math.sqrt(max(0.0, 1.0 - cos_i * cos_i))
        sin_r = math.sqrt(max(0.0, 1.0 - cos_r * cos_r))
        # cos(fi - fr) считается по проекциям L и V на плоскость касания.
        product = sin_i * sin_r
        if product > 1e-12:
            lx = light.direction[0] - normal[0] * cos_i
            ly = light.direction[1] - normal[1] * cos_i
            lz = light.direction[2] - normal[2] * cos_i
            vx = view_dir[0] - normal[0] * cos_r
            vy = view_dir[1] - normal[1] * cos_r
            vz = view_dir[2] - normal[2] * cos_r
            cos_delta = max(0.0, (lx * vx + ly * vy + lz * vz) / product)
        else:
            # Луч и взгляд совпадают по азимуту, разность углов равна нулю.
            cos_delta = 1.0
        # sin(a) * tan(b), где a — больший из углов, b — меньший.
        cos_max = max(cos_i, cos_r)
        cos_min = min(cos_i, cos_r)
        sin_alpha = math.sqrt(max(0.0, 1.0 - cos_max * cos_max))
        tan_beta = math.sqrt(max(0.0, 1.0 - cos_min * cos_min)) / cos_min
        factor = self._a + self._b * cos_delta * sin_alpha * tan_beta
        lit = self._lit_color(light)
        return tuple(b + c * cos_i * factor for b, c in zip(base, lit))


# Создаёт модель по разделу reflection_model файла конфигурации.
def create_model(section):
    model_type = section["type"]
    if model_type == "lambert":
        return LambertModel(section["albedo"])
    if model_type == "phong":
        return PhongModel(section["albedo"], section["shininess"], section["specular"])
    if model_type == "oren-nayar":
        return OrenNayarModel(section["albedo"], section["roughness"])
    raise ValueError(f"Неизвестная модель отражения {model_type!r}")


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _normalized(vector):
    length = math.sqrt(_dot(vector, vector))
    return (vector[0] / length, vector[1] / length, vector[2] / length)
