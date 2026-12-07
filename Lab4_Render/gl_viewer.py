import sys

from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *

from geometry import compute_vertex_normals


# Окно с моделью. Левая кнопка мыши вращает, колесо или + и - приближают,
# W включает каркас, R возвращает исходный вид, Esc закрывает окно.
class MeshViewer:
    START_YAW = 0.0
    START_PITCH = -35.0

    def __init__(self, mesh, title="Depth map shell", window_size=(900, 700)):
        if not mesh.points:
            raise ValueError("Нечего показывать: в сетке нет точек")
        self._mesh = mesh
        self._title = title
        self._window_size = window_size
        self._normals = compute_vertex_normals(mesh)
        self._center, self._radius = self._measure(mesh)
        self._yaw = self.START_YAW
        self._pitch = self.START_PITCH
        self._distance = self._radius * 3.0
        self._wireframe = False
        self._drag_from = None
        self._list_id = None

    # Центр и радиус описанной сферы. По ним камера ставится так, чтобы
    # модель любого размера помещалась в окно.
    @staticmethod
    def _measure(mesh):
        xs = [p.x for p in mesh.points]
        ys = [p.y for p in mesh.points]
        zs = [p.z for p in mesh.points]
        low = (min(xs), min(ys), min(zs))
        high = (max(xs), max(ys), max(zs))
        center = tuple((a + b) / 2.0 for a, b in zip(low, high))
        diagonal = sum((b - a) ** 2 for a, b in zip(low, high)) ** 0.5
        return center, (diagonal / 2.0 or 1.0)

    def show(self):
        glutInit()
        glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGB | GLUT_DEPTH)
        glutInitWindowSize(*self._window_size)
        glutCreateWindow(self._title.encode("utf-8"))
        self._prepare_scene()
        glutDisplayFunc(self._on_display)
        glutReshapeFunc(self._on_reshape)
        glutMouseFunc(self._on_mouse)
        glutMotionFunc(self._on_motion)
        glutKeyboardFunc(self._on_key)
        glutMainLoop()

    def _prepare_scene(self):
        glClearColor(0.12, 0.12, 0.15, 1.0)
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        glEnable(GL_COLOR_MATERIAL)
        # Рельеф можно рассматривать и с обратной стороны, поэтому свет
        # считаем для обеих сторон полигона.
        glLightModeli(GL_LIGHT_MODEL_TWO_SIDE, GL_TRUE)
        glLightfv(GL_LIGHT0, GL_AMBIENT, (0.25, 0.25, 0.25, 1.0))
        glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.9, 0.9, 0.9, 1.0))
        self._compile_model()

    # Модель один раз записывается в список команд видеокарты, а при каждой
    # перерисовке вызывается целиком. Иначе вращение тормозило бы
    # на больших картах.
    def _compile_model(self):
        self._list_id = glGenLists(1)
        glNewList(self._list_id, GL_COMPILE)
        glColor3d(0.75, 0.8, 0.9)
        points = self._mesh.points
        for polygon in self._mesh.polygons:
            glBegin(GL_POLYGON)
            for index in polygon.indices:
                glNormal3d(*self._normals[index])
                point = points[index]
                # Версия с d на конце принимает double, значит, координаты
                # доходят до видеокарты без сжатия до float.
                glVertex3d(point.x, point.y, point.z)
            glEnd()
        glEndList()

    def _on_display(self):
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        # Свет задаётся до перемещения камеры, поэтому он всегда светит
        # из точки наблюдения, как фонарик на лбу.
        glLightfv(GL_LIGHT0, GL_POSITION, (0.0, 0.0, 1.0, 0.0))
        gluLookAt(0.0, 0.0, self._distance, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)
        glRotated(self._pitch, 1.0, 0.0, 0.0)
        glRotated(self._yaw, 0.0, 1.0, 0.0)
        # Сдвигаем модель так, чтобы её центр оказался в точке вращения.
        glTranslated(-self._center[0], -self._center[1], -self._center[2])
        glPolygonMode(GL_FRONT_AND_BACK, GL_LINE if self._wireframe else GL_FILL)
        glCallList(self._list_id)
        glutSwapBuffers()

    def _on_reshape(self, width, height):
        height = max(height, 1)
        glViewport(0, 0, width, height)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(45.0, width / height, self._radius * 0.01, self._radius * 100.0)
        glMatrixMode(GL_MODELVIEW)

    def _on_mouse(self, button, state, x, y):
        if button == GLUT_LEFT_BUTTON:
            self._drag_from = (x, y) if state == GLUT_DOWN else None
        # Многие реализации GLUT сообщают о колесе как о кнопках 3 и 4.
        elif state == GLUT_DOWN and button == 3:
            self._zoom(0.9)
        elif state == GLUT_DOWN and button == 4:
            self._zoom(1.1)

    def _on_motion(self, x, y):
        if self._drag_from is None:
            return
        dx = x - self._drag_from[0]
        dy = y - self._drag_from[1]
        self._drag_from = (x, y)
        self._yaw += dx * 0.4
        # Наклон ограничен, чтобы модель не переворачивалась вверх ногами.
        self._pitch = max(-90.0, min(90.0, self._pitch + dy * 0.4))
        glutPostRedisplay()

    def _on_key(self, key, x, y):
        if key == b"\x1b":
            sys.exit(0)
        elif key in (b"w", b"W"):
            self._wireframe = not self._wireframe
        elif key == b"+":
            self._zoom(0.9)
        elif key == b"-":
            self._zoom(1.1)
        elif key in (b"r", b"R"):
            self._yaw = self.START_YAW
            self._pitch = self.START_PITCH
            self._distance = self._radius * 3.0
        glutPostRedisplay()

    def _zoom(self, factor):
        low = self._radius * 0.3
        high = self._radius * 20.0
        self._distance = max(low, min(high, self._distance * factor))
        glutPostRedisplay()