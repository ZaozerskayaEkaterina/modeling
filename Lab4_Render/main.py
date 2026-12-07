import argparse
import os
import sys

from bmp_io import read_bmp_size, write_bmp
from camera import Camera
from config import FORMAT_NAMES, load_config, resolve_path
from depth_map import DepthMap
from depth_sources import DatFileSource, NpyFileSource
from mesh_builders import GridMeshBuilder
from mesh_io import (ObjAsciiExporter, PlyAsciiExporter, PlyAsciiReader,
                     StlAsciiExporter)
from preview import show_depth_map
from reflections import Light, create_model
from renderer import Renderer


# Какой класс читает какой формат карты глубины.
SOURCE_BY_EXTENSION = {
    ".dat": DatFileSource,
    ".npy": NpyFileSource,
}

# Какой класс пишет какой формат оболочки. Выбор формата делается
# в файле конфигурации полем output.format.
EXPORTER_BY_FORMAT = {
    "obj": ObjAsciiExporter,
    "stl": StlAsciiExporter,
    "ply": PlyAsciiExporter,
}


def choose_source(path):
    extension = os.path.splitext(path)[1].lower()
    source_class = SOURCE_BY_EXTENSION.get(extension)
    if source_class is None:
        known = ", ".join(sorted(SOURCE_BY_EXTENSION))
        raise ValueError(f"Неизвестный формат {extension!r}, поддерживаются: {known}")
    return source_class(path)


def report_depth_map(source, depth_map):
    print(f"Источник данных: {source.describe()}")
    print(f"Размер карты: {depth_map.width} x {depth_map.height}")
    print(f"Точек, которые не фон: {depth_map.valid_count()}")
    depth_range = depth_map.depth_range()
    if depth_range is not None:
        print(f"Глубина: от {depth_range[0]:.4f} до {depth_range[1]:.4f}")


# Конвейер ЛР3: прочитать карту, построить сетку, записать оболочку.
def export_shell(config, source):
    input_section = config["input"]
    buffer = source.read()
    depth_map = DepthMap.from_buffer(buffer)
    builder = GridMeshBuilder(input_section["pixel_step"],
                              input_section["depth_scale"])
    mesh = builder.build(depth_map)
    output_section = config["output"]
    exporter = EXPORTER_BY_FORMAT[output_section["format"]]()
    output_path = resolve_path(config, output_section["file_name"])
    exporter.write(mesh, output_path)
    return depth_map, mesh, output_path


# Проверка записанной оболочки обратным чтением. Пока обратное чтение
# реализовано только для PLY, для остальных форматов просто сообщаем
# размер файла.
def verify_shell(mesh, output_path, file_format):
    if file_format == "ply":
        reread = PlyAsciiReader().read(output_path)
        print(f"Проверочное чтение: точек {len(reread.points)}, "
              f"полигонов {len(reread.polygons)}")
        print(f"Наибольшее расхождение координат: {mesh.max_deviation(reread)}")
    else:
        size = os.path.getsize(output_path)
        print(f"Размер выходного файла: {size} байт")


# Конвейер ЛР4: сформировать изображение оболочки по модели отражения
# из файла конфигурации и записать его в BMP.
def render_image(config, mesh):
    camera_section = config["camera"]
    camera = Camera(
        camera_section["position"], camera_section["target"],
        camera_section["up"], camera_section["fov_y_degrees"],
    )
    light_section = config["light"]
    light = Light(light_section["direction"], light_section["color"],
                  light_section["intensity"], light_section["ambient"])
    model = create_model(config["reflection_model"])
    output_section = config["output"]
    renderer = Renderer(output_section["image_width"],
                        output_section["image_height"],
                        camera, light, model)
    print(f"Модель отражения: {model.name}")
    print(f"Рендеринг {output_section['image_width']} x "
          f"{output_section['image_height']}...")
    pixels = renderer.render(mesh)
    image_path = resolve_path(config, output_section["image_file"])
    write_bmp(image_path, pixels)
    # Контрольное чтение: убеждаемся, что BMP записался без повреждений.
    written = read_bmp_size(image_path)
    print(f"Изображение записано: {os.path.abspath(image_path)} "
          f"({written[0]} x {written[1]})")
    return image_path


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Формирование изображения трехмерной поверхности по карте глубины"
    )
    parser.add_argument("config", nargs="?", default="config.json",
                        help="файл конфигурации JSON")
    parser.add_argument("--no-preview", action="store_true",
                        help="не показывать плоский график карты глубины")
    parser.add_argument("--no-window", action="store_true",
                        help="не открывать окно OpenGL")
    return parser.parse_args()


def main():
    args = parse_arguments()
    try:
        config = load_config(args.config)
        source = choose_source(resolve_path(config, config["input"]["file_name"]))
        depth_map, mesh, output_path = export_shell(config, source)
    except (OSError, ValueError, KeyError) as error:
        print(f"Ошибка: {error}")
        return 1

    report_depth_map(source, depth_map)
    print(f"Вершин: {len(mesh.points)}, полигонов: {len(mesh.polygons)}")
    print(f"Оболочка записана ({config['output']['format']}): "
          f"{os.path.abspath(output_path)}")
    try:
        verify_shell(mesh, output_path, config["output"]["format"])
        render_image(config, mesh)
    except (OSError, ValueError) as error:
        print(f"Ошибка: {error}")
        return 1

    if not args.no_preview:
        show_depth_map(depth_map)

    if not args.no_window:
        # Окно подключаем только здесь. Если PyOpenGL не установлен,
        # файлы к этому моменту уже записаны и ошибки не будет.
        try:
            from gl_viewer import MeshViewer
        except ImportError:
            print("PyOpenGL не установлен, окно не открыто")
            return 0
        MeshViewer(mesh).show()
    return 0


if __name__ == "__main__":
    sys.exit(main())
