from abc import ABC, abstractmethod

from geometry import Mesh, Point, Polygon


# repr у float в Python выдаёт самую короткую запись, которая при чтении
# даёт ровно то же число. Поэтому ни один из 8 байт значения не теряется,
# и при этом нет хвоста из лишних нулей.
def number_to_text(value):
    return repr(float(value))


class MeshExporter(ABC):
    @abstractmethod
    def write(self, mesh, path):
        pass


class MeshReader(ABC):
    @abstractmethod
    def read(self, path):
        pass


class PlyAsciiExporter(MeshExporter):
    def write(self, mesh, path):
        with open(path, "w", encoding="ascii", newline="\n") as out:
            out.write(self._header(mesh))
            for point in mesh.points:
                out.write(
                    f"{number_to_text(point.x)} {number_to_text(point.y)} "
                    f"{number_to_text(point.z)}\n"
                )
            # В строке полигона сначала число вершин, потом их номера.
            for polygon in mesh.polygons:
                numbers = " ".join(str(i) for i in polygon.indices)
                out.write(f"{len(polygon.indices)} {numbers}\n")

    # Координаты объявлены как double, иначе программа читающая файл
    # округлила бы их до float и ступеньки вернулись бы.
    def _header(self, mesh):
        lines = [
            "ply",
            "format ascii 1.0",
            "comment depth map shell",
            f"element vertex {len(mesh.points)}",
            "property double x",
            "property double y",
            "property double z",
            f"element face {len(mesh.polygons)}",
            "property list uchar int vertex_indices",
            "end_header",
        ]
        return "\n".join(lines) + "\n"


# Читает обратно то, что записал PlyAsciiExporter. Нужен для проверки,
# что файл получился правильным.
class PlyAsciiReader(MeshReader):
    def read(self, path):
        with open(path, "r", encoding="ascii") as file:
            lines = file.read().splitlines()
        if not lines or lines[0].strip() != "ply":
            raise ValueError("Это не PLY-файл")
        elements, cursor = self._parse_header(lines)

        mesh = Mesh()
        for name, count, properties in elements:
            chunk = lines[cursor:cursor + count]
            if len(chunk) < count:
                raise ValueError(f"В файле не хватает строк для элемента {name}")
            cursor += count
            if name == "vertex":
                self._read_vertices(mesh, chunk, properties)
            elif name == "face":
                self._read_faces(mesh, chunk)
        return mesh

    # Возвращает список элементов (имя, количество, имена свойств) и номер
    # строки, с которой начинаются данные.
    def _parse_header(self, lines):
        elements = []
        for number, line in enumerate(lines[1:], start=1):
            parts = line.split()
            if not parts:
                continue
            if parts[0] == "format" and parts[1] != "ascii":
                raise ValueError("Поддерживается только ASCII-формат")
            elif parts[0] == "element":
                elements.append((parts[1], int(parts[2]), []))
            elif parts[0] == "property":
                if not elements:
                    raise ValueError("Свойство объявлено до элемента")
                # Имя свойства всегда последнее слово. Это верно и для
                # обычных строк, и для списков вроде "property list uchar int vertex_indices".
                elements[-1][2].append(parts[-1])
            elif parts[0] == "end_header":
                return elements, number + 1
        raise ValueError("В заголовке нет end_header")

    def _read_vertices(self, mesh, chunk, properties):
        try:
            ix, iy, iz = properties.index("x"), properties.index("y"), properties.index("z")
        except ValueError:
            raise ValueError("У вершин нет свойств x, y, z")
        for line in chunk:
            parts = line.split()
            mesh.add_point(Point(float(parts[ix]), float(parts[iy]), float(parts[iz])))

    def _read_faces(self, mesh, chunk):
        for line in chunk:
            parts = line.split()
            size = int(parts[0])
            numbers = parts[1:1 + size]
            if len(numbers) != size:
                raise ValueError("В строке грани меньше вершин, чем заявлено")
            mesh.add_polygon(Polygon(int(n) for n in numbers))