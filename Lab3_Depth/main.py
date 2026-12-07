import argparse
import os
import sys

from depth_map import DepthMap
from depth_sources import DatFileSource, NpyFileSource
from mesh_builders import GridMeshBuilder
from mesh_io import PlyAsciiExporter, PlyAsciiReader
from preview import show_depth_map


# Какой класс читает какой формат. Чтобы поддержать новый формат, достаточно
# написать класс-источник и добавить сюда одну строку.
SOURCE_BY_EXTENSION = {
    ".dat": DatFileSource,
    ".npy": NpyFileSource,
}


def choose_source(path):
    extension = os.path.splitext(path)[1].lower()
    source_class = SOURCE_BY_EXTENSION.get(extension)
    if source_class is None:
        known = ", ".join(sorted(SOURCE_BY_EXTENSION))
        raise ValueError(f"Неизвестный формат {extension!r}, поддерживаются: {known}")
    return source_class(path)


# Весь конвейер по порядку: прочитать, собрать карту, построить сетку,
# записать. Функция принимает абстрактные источник, построитель и
# экспортёр и не знает, какие именно классы ей передали.
def convert(source, builder, exporter, output_path):
    buffer = source.read()
    depth_map = DepthMap.from_buffer(buffer)
    mesh = builder.build(depth_map)
    exporter.write(mesh, output_path)
    return depth_map, mesh


def report_depth_map(source, depth_map):
    print(f"Источник данных: {source.describe()}")
    print(f"Размер карты: {depth_map.width} x {depth_map.height}")
    print(f"Точек, которые не фон: {depth_map.valid_count()}")
    depth_range = depth_map.depth_range()
    if depth_range is not None:
        print(f"Глубина: от {depth_range[0]} до {depth_range[1]}")


# Читаем записанный файл обратно и сравниваем с тем, что было в памяти.
def verify_file(mesh, path):
    reread = PlyAsciiReader().read(path)
    print(f"Проверочное чтение: точек {len(reread.points)}, полигонов {len(reread.polygons)}")
    print(f"Наибольшее расхождение координат: {mesh.max_deviation(reread)}")


def parse_arguments():
    parser = argparse.ArgumentParser(description="Конвертация карты глубины в PLY")
    parser.add_argument("input", nargs="?", default="DepthMap_3.dat", help="файл карты глубины")
    parser.add_argument("-o", "--output", default="model_3.ply", help="выходной .ply")
    parser.add_argument("--step", type=float, default=1.0, help="расстояние между пикселями")
    parser.add_argument("--depth-scale", type=float, default=1.0,
                        help="множитель глубины, отрицательное значение переворачивает рельеф")
    parser.add_argument("--no-preview", action="store_true", help="не показывать плоский график")
    parser.add_argument("--no-window", action="store_true", help="не открывать окно OpenGL")
    return parser.parse_args()


def main():
    args = parse_arguments()
    try:
        source = choose_source(args.input)
        builder = GridMeshBuilder(args.step, args.depth_scale)
        depth_map, mesh = convert(source, builder, PlyAsciiExporter(), args.output)
    except (OSError, ValueError) as error:
        print(f"Ошибка: {error}")
        return 1

    report_depth_map(source, depth_map)
    print(f"Вершин: {len(mesh.points)}, полигонов: {len(mesh.polygons)}")
    print(f"Файл записан: {os.path.abspath(args.output)}")
    verify_file(mesh, args.output)

    if not args.no_preview:
        show_depth_map(depth_map)

    if not args.no_window:
        # Окно подключаем только здесь. Если PyOpenGL не установлен,
        # файл к этому моменту уже записан и ошибки не будет.
        try:
            from gl_viewer import MeshViewer
        except ImportError:
            print("PyOpenGL не установлен, окно не открыто")
            return 0
        MeshViewer(mesh).show()
    return 0


if __name__ == "__main__":
    sys.exit(main())