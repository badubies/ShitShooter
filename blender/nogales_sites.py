import math
import random

import shitshooter_maps as maps

import nogales_places as places
from nogales_kit import Frame, block, clear, material, rbox, solid, text

WHITE = material("white plaster", (0.93, 0.93, 0.91))
CREAM = material("office cream plaster", (0.90, 0.83, 0.66))
MAROON = material("office plaster", (0.42, 0.10, 0.14))
ROOF = material("solar roof metal", (0.20, 0.24, 0.32))
CONCRETE = material("frame concrete", (0.70, 0.68, 0.63))
DESK = material("desk wood", (0.55, 0.38, 0.22))
CABINET = material("cabinet metal", (0.35, 0.40, 0.42))
YELLOW = material("play wall paint", (0.88, 0.68, 0.20))
RED = material("play red paint", (0.82, 0.14, 0.10))
BLUE = material("hoop paint", (0.10, 0.30, 0.75))
GREEN = material("play green paint", (0.16, 0.55, 0.28))
STEEL = material("play bar metal", (0.60, 0.62, 0.66))
WOOD = material("bench wood", (0.60, 0.42, 0.24))
LINE = material("line paint", (0.95, 0.95, 0.90))
PAVE = material("plaza concrete", (0.66, 0.66, 0.62))
WATER = material("pond paint", (0.16, 0.34, 0.20))

rng = random.Random(5)


def rooms(frame, size, paint, count, sign=""):
    u, v = size[0] / 2, size[1] / 2
    frame.slab(0, 0, size, 0.1, CONCRETE)
    wide = size[0] / count
    openings = []
    for k in range(count):
        openings.append((wide * k + wide * 0.3, 1.8, 0, 2.6))
        openings.append((wide * k + wide * 0.72, 1.6, 1.1, 2.4))
    ends = [(v, 1.6, 0, 2.6)]
    frame.shell(size, 3.4, paint, (openings, ends, openings, ends))
    for k in range(1, count):
        frame.wall((-u + wide * k, -v), (-u + wide * k, v), 3.4, paint, [(v, 1.8, 0, 2.6)], 0.3, 0.0)
    for k in range(count):
        middle = -u + wide * (k + 0.5)
        frame.box(middle - wide * 0.2, v - 1.4, (1.8, 0.8), 0.0, 0.95, DESK)
        frame.box(middle + wide * 0.3, -v + 1.2, (0.6, 1.4), 0.0, 1.9, CABINET)
    frame.box(0, 0, (size[0] + 0.6, size[1] + 0.6), 3.4, 3.7, ROOF, False)
    if sign:
        front(frame, size, sign)


def front(frame, size, word):
    v = -size[1] / 2 - 0.45
    frame.box(0, v, (len(word) * 0.6 + 1.0, 0.12), 3.7, 4.55, WHITE, False)
    right = (math.cos(frame.angle), math.sin(frame.angle))
    out = (math.sin(frame.angle) * 0.14, -math.cos(frame.angle) * 0.14)
    text(word, frame.at(0, v), right, out, frame.floor + 3.82, 0.09, MAROON)


def roof_way(frame, size):
    frame.stairs(-size[0] / 2 + 1.0, -size[1] / 2 - 1.4, 3.7, 2.0, CONCRETE, (1, 0))
    frame.box(-size[0] / 2 + 8.0, -size[1] / 2 - 0.9, (3.0, 2.2), 3.35, 3.7, CONCRETE, False)
    for sign in (-1, 1):
        frame.box(0, sign * size[1] / 2, (size[0] * 0.5, 0.3), 3.7, 4.6, CONCRETE, False)


def offices(at, height):
    plan = (((9, 211), -28, (18.0, 11.0), CREAM, 3, "INSTITUTO DEL DEPORTE"), ((3, 246), -28, (16.0, 9.0), WHITE, 2, "BUGAMBILIAS"),
            ((-26, 263), -28, (22.0, 8.0), WHITE, 4, ""), ((-50, 207), -28, (26.0, 7.0), CREAM, 4, "VESTIDORES"),
            ((2, 112), 62, (20.0, 10.0), WHITE, 3, ""), ((-84, 34), 62, (14.0, 8.0), WHITE, 2, ""))
    for k, (spot, degrees, size, paint, count, sign) in enumerate(plan):
        here = at(spot)
        frame = Frame(here, math.radians(degrees), height(*here))
        rooms(frame, size, paint, count, sign)
        if k in (0, 3):
            roof_way(frame, size)


def arc(frame, u, v, radius, start, end, tall, paint):
    steps = max(3, int((end - start) * radius / 70))
    for k in range(steps):
        angle = math.radians(start + (end - start) * (k + 0.5) / steps)
        length = math.radians(end - start) * radius / steps
        rbox((*frame.at(u + math.cos(angle) * radius, v + math.sin(angle) * radius), frame.floor + tall / 2 - 0.3),
             (length + 0.15, 0.5, tall + 0.6), frame.angle + angle + math.pi / 2, 0.0, 0.0, paint, True)


def slide(frame, u, v):
    for du in (-1.2, 1.2):
        for dv in (-1.2, 1.2):
            frame.box(u + du, v + dv, (0.22, 0.22), 0.0, 3.4, BLUE)
    frame.box(u, v, (2.8, 2.8), 1.8, 2.0, WOOD, False)
    frame.box(u, v, (3.0, 3.0), 3.4, 3.6, RED, False)
    frame.stairs(u - 3.9, v, 2.0, 1.4, WOOD, (1, 0))
    rbox((*frame.at(u + 3.2, v), frame.floor + 1.05), (4.2, 1.1, 0.16), frame.angle, -0.46, 0.0, YELLOW, True)


def swings(frame, u, v):
    for du in (-3.5, 3.5):
        for lean in (-0.9, 0.9):
            rbox((*frame.at(u + du, v + lean / 2), frame.floor + 1.3), (0.18, 0.18, 2.9), frame.angle, 0.0,
                 math.copysign(0.33, lean), RED, False)
        frame.box(u + du, v, (0.3, 1.2), 0.0, 0.5, RED)
    frame.box(u, v, (7.4, 0.18), 2.6, 2.78, RED, False)
    for du in (-2.0, 0.0, 2.0):
        for side in (-0.3, 0.3):
            frame.box(u + du + side, v, (0.05, 0.05), 0.6, 2.6, STEEL, False)
        frame.box(u + du, v, (0.75, 0.35), 0.5, 0.6, BLUE, False)


def climber(frame, u, v):
    for du in (-1.5, 0.0, 1.5):
        for dv in (-1.5, 1.5):
            frame.box(u + du, v + dv, (0.16, 0.16), 0.0, 2.4, GREEN)
    for z in (0.8, 1.6, 2.35):
        for dv in (-1.5, 1.5):
            frame.box(u, v + dv, (3.2, 0.12), z, z + 0.1, GREEN, False)
    frame.box(u, v, (3.2, 3.2), 2.4, 2.5, WOOD, False)
    frame.stairs(u - 3.2, v, 2.5, 1.2, WOOD, (1, 0))


def seesaw(frame, u, v):
    frame.box(u, v, (0.5, 0.6), 0.0, 0.6, STEEL)
    rbox((*frame.at(u, v), frame.floor + 0.7), (4.2, 0.45, 0.14), frame.angle, 0.22, 0.0, RED, True)


def bench(frame, u, v):
    frame.box(u, v, (2.4, 0.5), 0.35, 0.5, WOOD)
    frame.box(u, v + 0.28, (2.4, 0.12), 0.5, 1.1, WOOD, False)


def hut(frame, u, v):
    for k in range(6):
        angle = math.tau * k / 6
        if k % 3:
            rbox((*frame.at(u + math.cos(angle) * 2.6, v + math.sin(angle) * 2.6), frame.floor + 0.8), (2.6, 0.35, 2.0),
                 frame.angle + angle + math.pi / 2, 0.0, 0.0, YELLOW, True)
        rbox((*frame.at(u + math.cos(angle) * 1.5, v + math.sin(angle) * 1.5), frame.floor + 2.6), (3.2, 2.4, 0.14),
             frame.angle + angle, -0.42, 0.0, RED, False)


def playground(frame):
    for u, v, radius, start, end in ((-16, -14, 7, 0, 130), (14, -12, 8, 70, 200), (-2, 4, 10, 200, 300), (12, 14, 7, 180, 320),
                                     (-15, 16, 6, 300, 420), (-22, -2, 5, 90, 250), (20, 2, 5, 270, 420)):
        arc(frame, u, v, radius, start, end, 1.1, YELLOW)
    for u, v in ((-10, -16), (13, 7)):
        slide(frame, u, v)
    for u, v in ((8, -18), (-14, 8)):
        swings(frame, u, v)
    for u, v in ((-4, -6), (18, -20), (2, 18)):
        climber(frame, u, v)
    for u, v in ((2, -12), (6, 2), (-20, -12)):
        seesaw(frame, u, v)
    for u, v in ((-6, 12), (17, 17)):
        hut(frame, u, v)
    for u, v in ((-20, 24), (-8, 24), (6, 24), (20, -6), (-24, -20), (0, -24)):
        bench(frame, u, v)
    for u, v in ((-22, 10), (23, 10), (-6, -22), (10, 22)):
        places.palm(frame.at(u, v), frame.floor, 5.0)


def plaza(frame, size):
    faded = [material(f"faded court paint {k}", rgb) for k, rgb in
             enumerate(((0.40, 0.56, 0.46), (0.72, 0.46, 0.30), (0.36, 0.46, 0.62)))]
    frame.slab(0, 0, size, 0.08, PAVE)
    for k, v in enumerate((-10.5, 10.5)):
        frame.box(0, v, (30.0, 17.0), 0.0, 0.1, faded[0 if k else 2], False)
        frame.box(0, v, (7.0, 7.0), 0.0, 0.115, faded[1], False)
        for du, dv, shape in ((0, -7.5, (28.0, 0.18)), (0, 7.5, (28.0, 0.18)), (-14, 0, (0.18, 15.0)), (14, 0, (0.18, 15.0)), (0, 0, (0.18, 15.0))):
            frame.box(du, v + dv, shape, 0.0, 0.13, LINE, False)
        for sign in (-1, 1):
            for step in range(8):
                frame.box(sign * (16.5 - step * step * 0.045), v, (0.28, 0.28), step * 0.4, step * 0.4 + 0.45, BLUE, step < 3)
            frame.box(sign * 13.8, v, (0.15, 1.8), 2.9, 4.0, LINE, False)
            frame.box(sign * 13.4, v, (0.6, 0.6), 3.0, 3.1, RED, False)
    border(frame, size)


def border(frame, size):
    u, v = size[0] / 2, size[1] / 2
    green = material("windscreen paint", (0.10, 0.42, 0.26))
    for k in range(int(size[0])):
        at = -u + k + 0.5
        if k % 14 > 3:
            frame.box(at, v, (0.18, 0.12), 0.0, 1.5, WHITE, False)
            frame.box(at, v, (1.0, 0.2), 0.0, 0.35 + 0.15 * abs(math.sin(k * 0.8)), green, False)
    for start in (-u, 4.0):
        block(frame.at(start + u / 2 - 2.0, v), (u - 6.0, 0.2), frame.angle)
    for at in (-9.0, 9.0):
        frame.box(-u, at, (0.5, 12.0), -0.5, 3.0, WHITE)
        for k, tone in enumerate(rng.sample(places.MURAL, 5)):
            frame.box(-u + 0.3, at - 4.8 + k * 2.4, (0.08, 2.4), 0.4, 2.7, tone, False)
    for at in (-12.0, 0.0, 12.0):
        places.picnic(frame, at, v + 2.6)
        places.palm(frame.at(at + 6.0, v + 3.0), frame.floor)
    for du, dv in ((u - 1.5, 0.0), (-u + 3.0, -v + 2.0)):
        rbox((*frame.at(du, dv), frame.floor + 0.6), (2.2, 1.7, 1.4), 0.7, 0.2, 0.15, material("boulder rock", (0.55, 0.45, 0.36)), True)


def ring_wall(center, floor, radius, parts, gaps, wall):
    for k in range(parts):
        angle = math.tau * k / parts
        if k % (parts // gaps) == 0:
            continue
        spot = (center[0] + math.cos(angle) * radius, center[1] + math.sin(angle) * radius)
        rbox((*spot, floor + wall[1] / 2 - 0.4), (math.tau * radius / parts + 0.2, 0.5, wall[1] + 0.8), angle + math.pi / 2,
             0.0, 0.0, wall[0], True)


def arena(center, floor):
    ring_wall(center, floor, 15.0, 36, 3, (WHITE, 2.4))
    for row, radius in enumerate((13.8, 12.8, 11.8)):
        ring_wall(center, floor, radius, 30, 3, (CONCRETE, 1.35 - row * 0.45))


def fountain(center, floor):
    ring_wall(center, floor, 6.0, 18, 18, (CONCRETE, 0.6))
    solid([(center[0] + 5.6 * math.cos(math.tau * k / 4), center[1] + 5.6 * math.sin(math.tau * k / 4), floor + z)
           for z in (-0.5, 0.15) for k in range(4)], WATER)
    ring_wall(center, floor, 10.0, 24, 4, (CREAM, 1.0))


def grove(area, count, allowed, height):
    x0, y0, x1, y1 = area
    rock = material("boulder rock", (0.55, 0.45, 0.36))
    made = 0
    for _ in range(count * 4):
        spot = (rng.uniform(x0, x1), rng.uniform(y0, y1))
        if made >= count or not (allowed(spot) and clear(*spot, 2.5)):
            continue
        if made % 4 == 3:
            rbox((*spot, height(*spot) + 0.5), (rng.uniform(1.5, 3.0), rng.uniform(1.2, 2.4), 1.4), rng.uniform(0, 3), 0.2, 0.1, rock, True)
        else:
            tree = maps.prop(rng.choice(("oak", "pine", "pine", "pine_small")), *spot, turn=rng.uniform(0, 360))
            tree.scale = (rng.uniform(1.0, 1.4),) * 3
            block(spot, (1.0, 1.0))
        made += 1
