import json
import math
import os


# Все настройки программы лежат в одном JSON-файле. Этот модуль читает
# файл и проверяет, что нужные поля есть и имеют осмысленные значения.
# Остальные модули получают уже готовый словарь и про JSON ничего не знают.

# Какие строки в поле reflection_model.type разрешены и как их писать.
MODEL_NAMES = ("lambert", "phong", "oren-nayar")

# Какие форматы оболочки можно выбрать в поле output.format.
FORMAT_NAMES = ("obj", "stl", "ply")


def load_config(path):
    with open(path, "r", encoding="utf-8") as file:
        config = json.load(file)
    if not isinstance(config, dict):
        raise ValueError("Корень файла конфигурации должен быть объектом")
    config["_config_dir"] = os.path.dirname(os.path.abspath(path))
    _check_input(config)
    _check_output(config)
    _check_reflection_model(config)
    _check_light(config)
    _check_camera(config)
    return config


# Пути в файле задаются относительно самого файла конфигурации, а не той
# папки, откуда запустили программу. Так конфигурацию можно запускать
# из любого каталога.
def resolve_path(config, file_name):
    if os.path.isabs(file_name):
        return file_name
    return os.path.join(config["_config_dir"], file_name)


def _section(config, name):
    section = config.get(name)
    if not isinstance(section, dict):
        raise ValueError(f"В файле конфигурации нет раздела {name!r}")
    return section


def _check_input(config):
    section = _section(config, "input")
    file_name = section.get("file_name")
    if not isinstance(file_name, str) or not file_name:
        raise ValueError("В разделе input нужно непустое поле file_name")
    section.setdefault("pixel_step", 1.0)
    section.setdefault("depth_scale", 1.0)
    if section["pixel_step"] <= 0:
        raise ValueError("input.pixel_step должен быть положительным")


def _check_output(config):
    section = _section(config, "output")
    if not isinstance(section.get("file_name"), str) or not section["file_name"]:
        raise ValueError("В разделе output нужно непустое поле file_name")
    file_format = str(section.get("format", "")).lower()
    if file_format not in FORMAT_NAMES:
        raise ValueError(
            f"output.format должен быть одним из {FORMAT_NAMES}, получено {file_format!r}"
        )
    section["format"] = file_format
    if not isinstance(section.get("image_file"), str) or not section["image_file"]:
        raise ValueError("В разделе output нужно непустое поле image_file")
    width = int(section.get("image_width", 800))
    height = int(section.get("image_height", 600))
    if width <= 0 or height <= 0:
        raise ValueError("Размеры изображения должны быть положительными")
    section["image_width"] = width
    section["image_height"] = height


def _check_reflection_model(config):
    section = _section(config, "reflection_model")
    model_type = str(section.get("type", "")).lower()
    if model_type not in MODEL_NAMES:
        raise ValueError(
            f"reflection_model.type должен быть одним из {MODEL_NAMES}, получено {model_type!r}"
        )
    section["type"] = model_type
    section["albedo"] = _color(section.get("albedo", [0.8, 0.8, 0.8]), "reflection_model.albedo")
    if model_type == "phong":
        shininess = float(section.get("shininess", 32.0))
        if shininess <= 0:
            raise ValueError("reflection_model.shininess должен быть положительным")
        section["shininess"] = shininess
        section["specular"] = float(section.get("specular", 0.5))
    if model_type == "oren-nayar":
        roughness = float(section.get("roughness", 0.5))
        if roughness < 0:
            raise ValueError("reflection_model.roughness не может быть отрицательной")
        section["roughness"] = roughness


def _check_light(config):
    section = _section(config, "light")
    section["direction"] = _vector(section.get("direction"), "light.direction")
    section["color"] = _color(section.get("color", [1.0, 1.0, 1.0]), "light.color")
    section["intensity"] = float(section.get("intensity", 1.0))
    ambient = float(section.get("ambient", 0.15))
    if not 0.0 <= ambient <= 1.0:
        raise ValueError("light.ambient должен лежать в диапазоне от 0 до 1")
    section["ambient"] = ambient


def _check_camera(config):
    section = _section(config, "camera")
    section["position"] = _vector(section.get("position"), "camera.position")
    section["target"] = _vector(section.get("target"), "camera.target")
    section["up"] = _vector(section.get("up", [0.0, 1.0, 0.0]), "camera.up")
    fov = float(section.get("fov_y_degrees", 40.0))
    if not 0.0 < fov < 180.0:
        raise ValueError("camera.fov_y_degrees должен лежать между 0 и 180")
    section["fov_y_degrees"] = fov


# Три числа с ненулевой длиной. Так проверяются векторы направления
# и положения из файла конфигурации.
def _vector(value, name):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{name} должен быть списком из трёх чисел")
    vector = tuple(float(v) for v in value)
    if not all(math.isfinite(v) for v in vector):
        raise ValueError(f"В {name} есть NaN или бесконечность")
    if all(v == 0.0 for v in vector):
        raise ValueError(f"{name} не может быть нулевым вектором")
    return vector


def _color(value, name):
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValueError(f"{name} должен быть списком из трёх чисел")
    color = tuple(float(v) for v in value)
    if not all(0.0 <= channel <= 1.0 for channel in color):
        raise ValueError(f"Каналы {name} должны лежать в диапазоне от 0 до 1")
    return color
