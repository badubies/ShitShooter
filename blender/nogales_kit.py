import math

import bpy
from mathutils import Euler, Vector

BOX_FACES = ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
FOOTPRINTS = []
FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "J": "00111 00010 00010 00010 00010 10010 01100",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "G": "01111 10000 10000 10111 10001 10001 01110",
    "I": "11111 00100 00100 00100 00100 00100 11111",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "V": "10001 10001 10001 10001 10001 01010 00100",
}


def turned(x, y, angle):
    c, s = math.cos(angle), math.sin(angle)
    return x * c - y * s, x * s + y * c


def material(name, rgb):
    found = bpy.data.materials.get(name)
    if found:
        return found
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    made.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value = (*linear, 1.0)
    return made


def box(center, size, angle, low, top, paint, blocks=True):
    corners = []
    for z in (low, top):
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x, y = turned(sx * size[0] / 2, sy * size[1] / 2, angle)
            corners.append((center[0] + x, center[1] + y, z))
    mesh = bpy.data.meshes.new("solid")
    mesh.from_pydata(corners, [], BOX_FACES)
    mesh.materials.append(paint)
    obj = bpy.data.objects.new("solid", mesh)
    bpy.context.scene.collection.objects.link(obj)
    if blocks:
        block(center, size, angle)
    return obj


def block(center, size, angle=0.0):
    FOOTPRINTS.append((center, size[0] / 2, size[1] / 2, angle))


def solid(corners, paint):
    mesh = bpy.data.meshes.new("solid")
    mesh.from_pydata(corners, [], BOX_FACES)
    mesh.materials.append(paint)
    obj = bpy.data.objects.new("solid", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def rbox(center, size, yaw, pitch, roll, paint, blocks=True, length=None):
    turn = Euler((roll, -pitch, yaw), "XYZ").to_matrix()
    half = (length or size[0]) / 2, size[1] / 2, size[2] / 2
    corners = []
    for z in (-1, 1):
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            corners.append(tuple(Vector(center) + turn @ Vector((sx * half[0], sy * half[1], z * half[2]))))
    made = solid(corners, paint)
    if blocks:
        block((center[0], center[1]), (size[0], size[1]), yaw)
    return made


def vault(frame, size, base, rise, paint, parts=10, thick=0.4):
    half = size[1] / 2
    for part in range(parts):
        a, b = math.pi * part / parts, math.pi * (part + 1) / parts
        low = [(-half * math.cos(a), base + rise * math.sin(a)), (-half * math.cos(b), base + rise * math.sin(b))]
        ring = [(-size[0] / 2, 0), (size[0] / 2, 0), (size[0] / 2, 1), (-size[0] / 2, 1)]
        solid([(*frame.at(u, low[n][0]), frame.floor + low[n][1] + lift) for lift in (0.0, thick) for u, n in ring], paint)
        for u in (-size[0] / 2 + 0.3, size[0] / 2 - 0.3):
            top = min(low[0][1], low[1][1])
            if top - base > 0.2:
                frame.box(u, (low[0][0] + low[1][0]) / 2, (0.4, abs(low[1][0] - low[0][0])), base, top, paint, False)


def clear(x, y, room=1.2):
    for center, u, v, angle in FOOTPRINTS:
        dx, dy = turned(x - center[0], y - center[1], -angle)
        if math.hypot(max(abs(dx) - u, 0.0), max(abs(dy) - v, 0.0)) < room:
            return False
    return True


class Frame:
    def __init__(self, center, angle, floor):
        self.center, self.angle, self.floor = center, angle, floor

    def at(self, u, v):
        x, y = turned(u, v, self.angle)
        return self.center[0] + x, self.center[1] + y

    def box(self, u, v, size, low, top, paint, blocks=True):
        return box(self.at(u, v), size, self.angle, self.floor + low, self.floor + top, paint, blocks)

    def slab(self, u, v, size, top, paint, depth=1.2):
        return self.box(u, v, size, -depth, top, paint, False)

    def piece(self, a, b, start, end, low, top, paint, thick):
        length = math.dist(a, b)
        t = (start + end) / 2 / length
        u, v = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        box(self.at(u, v), (end - start, thick), self.angle + angle, self.floor + low, self.floor + top, paint)

    def wall(self, a, b, tall, paint, holes=(), thick=0.5, low=-1.0):
        done = 0.0
        for middle, width, sill, head in sorted(holes):
            start, end = middle - width / 2, middle + width / 2
            if start > done:
                self.piece(a, b, done, start, low, tall, paint, thick)
            if sill > 0:
                self.piece(a, b, start, end, low, sill, paint, thick)
            if head < tall:
                self.piece(a, b, start, end, head, tall, paint, thick)
            done = end
        if math.dist(a, b) > done:
            self.piece(a, b, done, math.dist(a, b), low, tall, paint, thick)

    def shell(self, size, tall, paint, holes):
        u, v = size[0] / 2, size[1] / 2
        corners = ((-u, -v), (u, -v), (u, v), (-u, v), (-u, -v))
        for side in range(4):
            self.wall(corners[side], corners[side + 1], tall, paint, holes[side])

    def steps(self, u, v, rows, size, paint, direction, rise=0.45, run=0.9):
        du, dv = direction
        width = (size, run) if dv else (run, size)
        for row in range(rows):
            self.box(u + du * row * run, v + dv * row * run, width, -0.6, rise * (row + 1), paint)

    def stairs(self, u, v, height, width, paint, direction):
        rows = math.ceil(height / 0.4)
        self.steps(u, v, rows, width, paint, direction, height / rows, 0.55)


def text(word, center, right, out, low, pixel, paint):
    wide = (len(word) * 6 - 1) * pixel
    angle = math.atan2(right[1], right[0])
    for k, letter in enumerate(word):
        for row, bits in enumerate(FONT.get(letter, "").split()):
            for start, run in runs(bits):
                along = -wide / 2 + (k * 6 + start + run / 2) * pixel
                place = (center[0] + right[0] * along + out[0], center[1] + right[1] * along + out[1])
                top = low + (7 - row) * pixel
                box(place, (run * pixel, 0.2), angle, top - pixel, top, paint, False)


def runs(bits):
    column = 0
    while column < len(bits):
        end = column
        while end < len(bits) and bits[end] == "1":
            end += 1
        if end > column:
            yield column, end - column
        column = end + 1
