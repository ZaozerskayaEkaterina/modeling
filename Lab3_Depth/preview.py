import numpy as np


# Плоский предпросмотр карты: цвет показывает глубину, фон остаётся пустым.
# matplotlib подключаем здесь, внутри функции, чтобы без него остальная
# программа продолжала работать.
def show_depth_map(depth_map):
    import matplotlib.pyplot as plt

    grid = depth_map.to_array()
    masked = np.ma.masked_where(grid == 0.0, grid)
    figure, axes = plt.subplots()
    image = axes.imshow(masked, cmap="viridis")
    figure.colorbar(image, ax=axes, label="глубина")
    axes.set_title("Карта глубины")
    plt.show()