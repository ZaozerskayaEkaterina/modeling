import struct


# Запись изображения в BMP без сторонних библиотек. Формат выбран
# самый простой: 24 бита на пиксель, без сжатия (BI_RGB), строки
# хранятся снизу вверх и дополняются нулями до границы 4 байта.
def write_bmp(path, pixels):
    height = len(pixels)
    if height == 0:
        raise ValueError("Изображение пустое")
    width = len(pixels[0])
    if any(len(row) != width for row in pixels):
        raise ValueError("Строки изображения разной длины")

    row_size = (width * 3 + 3) // 4 * 4  # размер строки с выравниванием
    padding = b"\x00" * (row_size - width * 3)
    pixel_data_size = row_size * height
    file_size = 14 + 40 + pixel_data_size

    with open(path, "wb") as file:
        # Заголовок файла (BITMAPFILEHEADER): тип «BM», размер файла,
        # смещение данных пикселей от начала файла.
        file.write(struct.pack("<2sIHHI", b"BM", file_size, 0, 0, 14 + 40))
        # Заголовок изображения (BITMAPINFOHEADER): размеры, 1 плоскость,
        # 24 бита на пиксель, без сжатия. Разрешение в пикселях на метр
        # не задаём (0), оно ни на что не влияет.
        file.write(struct.pack(
            "<IiiHHIIiiII",
            40, width, height, 1, 24, 0, pixel_data_size, 0, 0, 0, 0,
        ))
        # Строки записываются снизу вверх, каналы в порядке B, G, R.
        for row in reversed(pixels):
            line = bytearray()
            for r, g, b in row:
                line += bytes((b & 0xFF, g & 0xFF, r & 0xFF))
            file.write(bytes(line) + padding)


# Чтение записанного файла обратно: нужно, чтобы проверить, что картинка
# не повредилась при записи. Поддерживается только тот же вид BMP,
# который пишет write_bmp (24 бита, без сжатия).
def read_bmp_size(path):
    with open(path, "rb") as file:
        header = file.read(14 + 40)
    if len(header) < 54 or header[0:2] != b"BM":
        raise ValueError("Это не BMP-файл")
    width, height, planes, bits = struct.unpack_from("<iiHH", header, 18)
    if bits != 24:
        raise ValueError("Ожидается 24 бита на пиксель")
    return width, abs(height)
