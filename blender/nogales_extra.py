import math
import random

import shitshooter_maps as maps

import nogales_places as places
from nogales_entrance import agave
from nogales_kit import Frame, block, clear, material, rbox, text

WHITE = material("white plaster", (0.93, 0.93, 0.91))
MAROON = material("office plaster", (0.42, 0.10, 0.14))
ORANGE = material("grandstand plaster", (0.90, 0.52, 0.16))
TILE = material("roof tile paint", (0.72, 0.26, 0.18))
METAL_ROOF = material("roof corrugated", (0.62, 0.66, 0.70))
CONCRETE = material("frame concrete", (0.70, 0.68, 0.63))
PARTITION = material("stall metal", (0.45, 0.55, 0.62))
BLACK = material("support metal", (0.07, 0.07, 0.08))

rng = random.Random(23)


def sign(frame, v, word, z, pixel=0.08, paint=None):
    right = (math.cos(frame.angle), math.sin(frame.angle))
    out = (math.sin(frame.angle) * 0.14, -math.cos(frame.angle) * 0.14)
    text(word, frame.at(0, v), right, out, frame.floor + z, pixel, paint or MAROON)


def restroom(frame):
    frame.slab(0, 0, (13.0, 8.0), 0.1, CONCRETE)
    windows = [(x, 1.4, 2.2, 2.8) for x in (2.0, 5.0, 8.0, 11.0)]
    front = [(3.2, 1.6, 0, 2.6), (9.8, 1.6, 0, 2.6)]
    frame.shell((13.0, 8.0), 3.2, WHITE, (front, [(4.0, 1.4, 2.2, 2.8)], windows, [(4.0, 1.4, 2.2, 2.8)]))
    frame.wall((0.0, -4.0), (0.0, 4.0), 3.2, WHITE, [], 0.3, 0.0)
    for side in (-1, 1):
        for k in range(3):
            frame.box(side * (1.6 + k * 1.7), 2.8, (0.1, 2.0), 0.0, 1.9, PARTITION)
        frame.box(side * 5.9, -0.8, (0.6, 2.6), 0.0, 0.95, CONCRETE)
        frame.box(side * 3.3, -6.0, (3.4, 0.35), -0.5, 2.3, ORANGE)
    frame.box(0, 0, (13.6, 8.6), 3.2, 3.5, METAL_ROOF, False)
    frame.stairs(-3.0, 5.4, 3.5, 1.8, CONCRETE, (1, 0))
    frame.box(3.0, 5.0, (2.4, 1.8), 3.15, 3.5, CONCRETE, False)
    for side, word in ((-1, "HOMBRES"), (1, "MUJERES")):
        place = Frame(frame.at(side * 3.3, 0.0), frame.angle, frame.floor)
        sign(place, -4.3, word, 2.62)


def red_roof(frame):
    size = (9.0, 7.0)
    frame.slab(0, 0, size, 0.1, CONCRETE)
    frame.shell(size, 3.0, WHITE, ([(4.5, 1.6, 0, 2.4)], [(3.5, 1.4, 1.0, 2.2)], [(2.5, 1.4, 1.0, 2.2), (6.5, 1.6, 0, 2.4)], [(3.5, 1.4, 1.0, 2.2)]))
    for side in (-1, 1):
        rbox((*frame.at(0, side * 1.95), frame.floor + 3.75), (10.0, 4.4, 0.18), frame.angle, 0.0, -side * 0.36, TILE, True)
    frame.box(1.5, 0.5, (1.8, 0.8), 0.0, 1.0, MAROON)


def coffee(frame):
    frame.box(0, 0.9, (4.0, 0.3), -0.3, 2.8, MAROON)
    for u in (-2.0, 2.0):
        frame.box(u, 0, (0.3, 2.0), -0.3, 2.8, MAROON)
    frame.box(0, -0.9, (3.8, 0.6), 0.0, 1.1, WHITE)
    frame.box(0, 0, (4.6, 2.8), 2.8, 3.0, METAL_ROOF, False)
    frame.box(0, -1.45, (4.4, 0.12), 3.0, 3.75, WHITE, False)
    sign(frame, -1.5, "ERA COFFEE", 3.1, 0.065)


def stand(frame, length, paint):
    frame.steps(0, 0.0, 4, length, CONCRETE, (0, 1))
    frame.box(0, 3.9, (length, 0.3), -0.5, 4.2, paint)
    count = int(length / 7) + 1
    for k in range(count):
        u = -length / 2 + 0.3 + k * (length - 0.6) / (count - 1)
        frame.box(u, -0.3, (0.25, 0.25), 0.0, 4.6, BLACK)
    frame.box(0, 1.7, (length + 1.0, 5.2), 4.6, 4.8, METAL_ROOF, False)


def bleacher_block(frame):
    frame.steps(0, -4.0, 8, 16.0, WHITE, (0, 1))


def warehouse(frame, size, word):
    u, v = size[0] / 2, size[1] / 2
    frame.shell(size, 7.0, WHITE, ([(u, 4.0, 0, 3.4)], [], [(u, 4.0, 0, 3.4)], []))
    frame.slab(0, 0, size, 0.1, CONCRETE)
    frame.box(0, 0, (size[0] + 0.5, size[1] + 0.5), 7.0, 7.3, METAL_ROOF, False)
    sign(frame, -v - 0.4, word, 5.0, 0.18)


def terraces(frame):
    for row, (v, start) in enumerate(((-6.0, -22.0), (10.0, -18.0), (22.0, -24.0))):
        u = start
        for k in range(9):
            lift = 2.2 if (k + row) % 2 else -2.2
            a, b = (u, v - lift / 2), (u + 4.4, v + lift / 2)
            if k % 4 != 2:
                frame.wall(a, b, 0.9, ORANGE if k % 3 == 0 else WHITE, [], 0.45, -0.6)
            u += 4.4


def on_hill(spot, floor):
    pick = rng.random()
    if pick < 0.05:
        agave(Frame(spot, rng.uniform(0, 3), floor), 0.0, 0.0, 0.0)
        return
    kind = "bush" if pick < 0.62 else "oak" if pick < 0.8 else "pine_small"
    tree = maps.prop(kind, *spot, turn=rng.uniform(0, 360))
    tree.scale = (rng.uniform(0.9, 1.9),) * 3


def hills(bounds, allowed, height, count):
    x0, y0, x1, y1 = bounds
    made = tries = 0
    while made < count and tries < count * 6:
        tries += 1
        spot = (rng.uniform(x0, x1), rng.uniform(y0, y1))
        patch = maps.fractal(spot[0] / 34.0, spot[1] / 34.0, 2, 63)
        if patch > -0.15 and allowed(spot) and clear(*spot, 1.5):
            on_hill(spot, height(*spot))
            made += 1
    return made


def line_of_trees(points, away, kind, step, allowed, height, size=(1.2, 1.7)):
    for a, b in zip(points, points[1:]):
        length = math.dist(a, b)
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        for k in range(int(length / step)):
            t = (k + 0.5) * step / length
            spot = (a[0] + (b[0] - a[0]) * t - math.sin(angle) * away, a[1] + (b[1] - a[1]) * t + math.cos(angle) * away)
            if not (allowed(spot) and clear(*spot, 2.2)):
                continue
            if kind == "palm":
                places.palm(spot, height(*spot), 5.0)
                continue
            tree = maps.prop(kind, *spot, turn=rng.uniform(0, 360))
            tree.scale = (rng.uniform(*size),) * 3
            block(spot, (0.9, 0.9))
