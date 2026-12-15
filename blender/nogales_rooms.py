import math

import bpy

from nogales_kit import Frame, material, text

BRICK = material("wall brick", (0.62, 0.32, 0.22))
WALL = material("wall plaster", (0.86, 0.78, 0.62))
TRIM = material("trim paint", (0.45, 0.10, 0.14))
ROOF = material("roof corrugated", (0.45, 0.50, 0.55))
CONCRETE = material("stand concrete", (0.66, 0.66, 0.62))
SEAT = material("seat paint", (0.14, 0.33, 0.62))
WOOD = material("floor wood", (0.72, 0.52, 0.30))
LINE = material("line paint", (0.95, 0.95, 0.90))
METAL = material("post metal", (0.90, 0.90, 0.88))
LOCKER = material("locker metal", (0.20, 0.38, 0.34))
WATER = material("water paint", (0.20, 0.52, 0.74))
MAT = material("mat paint", (0.16, 0.22, 0.45))


def lamp(frame, u, v, high, watts, reach=28.0):
    light = bpy.data.lights.new("lamp", "POINT")
    light.energy, light.color = watts, (1.0, 0.94, 0.82)
    light.use_custom_distance, light.cutoff_distance = True, reach
    obj = bpy.data.objects.new("lamp", light)
    obj.location = (*frame.at(u, v), frame.floor + high)
    bpy.context.scene.collection.objects.link(obj)


def sub(frame, u, turn):
    return Frame(frame.at(u, 0), frame.angle + turn, frame.floor)


def court(hall, u):
    floor = sub(hall, u, math.pi / 2)
    floor.slab(0, 0, (24.0, 13.0), 0.14, TRIM)
    for du, dv, size in ((0, -6.4, (24.0, 0.18)), (0, 6.4, (24.0, 0.18)), (-12, 0, (0.18, 13.0)), (12, 0, (0.18, 13.0)),
                         (0, 0, (0.18, 13.0)), (-7.0, 0, (0.18, 4.4)), (7.0, 0, (0.18, 4.4)),
                         (-9.5, -2.2, (5.0, 0.18)), (-9.5, 2.2, (5.0, 0.18)), (9.5, -2.2, (5.0, 0.18)), (9.5, 2.2, (5.0, 0.18))):
        floor.box(du, dv, size, 0.0, 0.16, LINE, False)
    for sign in (-1, 1):
        floor.box(sign * 12.6, 0, (0.3, 0.3), 0.0, 3.4, METAL)
        floor.box(sign * 12.0, 0, (0.15, 1.8), 2.9, 4.0, LINE)
        floor.box(sign * 11.6, 0, (0.6, 0.6), 3.0, 3.1, TRIM, False)


def bleachers(hall):
    for sign in (-1, 1):
        for u, length in ((-15.5, 8.0), (0.25, 13.0), (16.0, 8.0)):
            hall.steps(u, sign * 12.8, 5, length, CONCRETE, (0, sign))
            for row in (1, 3):
                hall.box(u, sign * (12.8 + row * 0.9), (length - 1.0, 0.3), 0.45 * (row + 1), 0.45 * (row + 1) + 0.08, SEAT, False)


def lockers(hall):
    hall.wall((-27.0, -16.75), (-27.0, 16.75), 3.6, WALL, [(8.0, 3.0, 0, 2.8), (25.5, 3.0, 0, 2.8)], 0.4, 0.0)
    hall.wall((-37.75, 0.0), (-27.0, 0.0), 3.6, WALL, [(5.5, 2.4, 0, 2.6)], 0.4, 0.0)
    hall.box(-32.4, 0, (11.2, 34.0), 3.6, 4.0, CONCRETE, False)
    for v in (-10.0, -5.0, 5.0, 10.0):
        hall.box(-34.5, v, (4.0, 0.8), 0.0, 2.1, LOCKER)
        hall.box(-30.5, v, (2.6, 0.6), 0.0, 0.5, WOOD)
    hall.wall((-27.0, -11.0), (-27.0, 11.0), 5.0, TRIM, [(5.0, 3.0, 4.0, 5.0), (17.0, 3.0, 4.0, 5.0)], 0.3, 4.0)
    for sign in (-1, 1):
        hall.stairs(-20.9, sign * 14.5, 4.0, 2.4, CONCRETE, (-1, 0))


def lobby(hall):
    hall.wall((27.0, -16.75), (27.0, 16.75), 3.6, WALL, [(6.0, 3.0, 0, 2.8), (16.75, 6.0, 0, 3.0), (27.5, 3.0, 0, 2.8)], 0.4, 0.0)
    for sign in (-1, 1):
        hall.wall((27.0, sign * 7.0), (34.0, sign * 7.0), 3.6, WALL, [(3.5, 2.4, 0, 2.6)], 0.4, 0.0)
        hall.wall((34.0, sign * 7.0), (34.0, sign * 16.75), 3.6, WALL, [(5.0, 2.4, 0, 2.6)], 0.4, 0.0)
        hall.box(30.5, sign * 12.0, (2.0, 1.0), 0.0, 1.0, WOOD)
        hall.stairs(21.4, sign * 14.5, 4.0, 2.4, CONCRETE, (1, 0))
    hall.box(32.5, 0, (11.0, 34.0), 3.6, 4.0, CONCRETE, False)
    for v, width in ((-9.0, 7.0), (0.0, 6.0), (9.0, 7.0)):
        hall.box(27.1, v, (0.3, width), 4.0, 5.0, TRIM, False)
    hall.box(36.0, 0, (1.2, 6.0), 0.0, 1.1, WOOD)


def gym_walls(hall, size):
    u, v = size[0] / 2, size[1] / 2
    doors = [u - 8.5, u + 9.0, u + 32.0]
    high = [(u + at, 4.0, 4.4, 6.0) for at in (-22.0, -8.0, 8.0, 22.0)]
    low = [(middle, 3.6, 0, 3.4) for middle in doors]
    side = sorted(low + [w for w in high if all(abs(w[0] - d) > 4.0 for d in doors)])
    mirrored = sorted((2 * u - middle, width, sill, head) for middle, width, sill, head in side)
    ends = ([(v, 7.0, 0, 3.6)], [(v - 8.0, 3.0, 0, 2.8), (v + 8.0, 3.0, 0, 2.8)])
    hall.shell(size, 10.0, BRICK, (side, ends[0], mirrored, ends[1]))


def gym_front(hall, size):
    half = size[1] / 2 + 0.4
    for sign in (-1, 1):
        hall.box(0, sign * half, (size[0] + 1.0, 0.3), 9.0, 10.0, TRIM, False)
    hall.box(0, half, (36.0, 0.2), 6.6, 9.0, WALL, False)
    right = (-math.cos(hall.angle), -math.sin(hall.angle))
    out = (-math.sin(hall.angle) * 0.25, math.cos(hall.angle) * 0.25)
    text("GIMNASIO SANGRE MOLINA", hall.at(0, half), right, out, hall.floor + 6.9, 0.25, TRIM)


def gym(hall, size):
    hall.slab(0, 0, size, 0.1, WOOD)
    gym_walls(hall, size)
    gym_front(hall, size)
    hall.box(0, 0, (size[0] + 1.2, size[1] + 1.2), 10.0, 10.4, ROOF, False)
    for u in (-16.5, 0.5, 17.5):
        court(hall, u)
        lamp(hall, u, -7.0, 8.8, 5000.0)
        lamp(hall, u, 7.0, 8.8, 5000.0)
    bleachers(hall)
    lockers(hall)
    lobby(hall)
    for u in (-32.0, 32.0):
        lamp(hall, u, 0.0, 3.1, 900.0, 12.0)


def centre_room(hall, su, sv):
    u, v = su * 12.0, sv * 11.0
    if su < 0 and sv < 0:
        hall.box(u, v, (8.0, 8.0), 0.0, 0.45, MAT)
        for du, dv in ((-3.8, -3.8), (3.8, -3.8), (3.8, 3.8), (-3.8, 3.8)):
            hall.box(u + du, v + dv, (0.3, 0.3), 0.45, 1.7, TRIM)
        return
    for k in range(-1, 2):
        hall.box(u + k * 5.0, v + sv * 3.0, (2.2, 1.0), 0.0, 1.1, WOOD if su > 0 else LOCKER)
        hall.box(u + k * 5.0, v - sv * 3.0, (1.4, 1.4), 0.0, 1.4 if k else 2.3, CONCRETE)


def centre(hall, size):
    u, v = size[0] / 2, size[1] / 2
    hall.slab(0, 0, size, 0.1, CONCRETE)
    door = [(u, 5.0, 0, 3.2)]
    windows = [(u - 12.0, 3.0, 1.2, 2.8), (u + 12.0, 3.0, 1.2, 2.8)]
    hall.shell(size, 5.0, WALL, ([windows[0], *door, windows[1]], [(v - 11.0, 3.0, 0, 3.0), (v + 11.0, 3.0, 0, 3.0)]) * 2)
    for su in (-1, 1):
        hall.wall((su * 3.5, -v), (su * 3.5, v), 5.0, WALL, [(v - 11.0, 3.0, 0, 3.0), (v + 11.0, 3.0, 0, 3.0)], 0.4, 0.0)
        hall.wall((su * 3.5, 0.0), (su * u, 0.0), 5.0, WALL, [((u - 3.5) / 2, 2.6, 0, 2.8)], 0.4, 0.0)
        for sv in (-1, 1):
            centre_room(hall, su, sv)
            lamp(hall, su * 12.0, sv * 11.0, 4.3, 1500.0, 16.0)
    hall.box(0, 0, (size[0] + 0.6, size[1] + 0.6), 5.0, 5.4, ROOF, False)
    for a, b, holes in (((-u, -v), (u, -v), [(u + 13.0, 3.0, 5.4, 6.6)]), ((u, -v), (u, v), []), ((u, v), (-u, v), []), ((-u, v), (-u, -v), [])):
        hall.wall(a, b, 6.4, TRIM, holes, 0.4, 5.4)
    hall.stairs(4.0, -v - 1.5, 5.4, 2.4, CONCRETE, (1, 0))
    hall.box(13.0, -v - 1.0, (3.4, 2.4), 5.0, 5.4, CONCRETE, False)


def pool(deck, size):
    u, v = size[0] / 2, size[1] / 2
    wide, deep = size[0] - 12.0, size[1] - 10.0
    deck.slab(0, 0, size, 0.06, CONCRETE)
    deck.shell(size, 2.6, WALL, ([(u / 2, 5.0, 0, 3.0), (u * 1.5, 5.0, 0, 3.0)], [(v, 5.0, 0, 3.0)]) * 2)
    deck.slab(0, 0, (wide, deep), 0.12, WATER)
    for k in range(1, 6):
        deck.box(0, -deep / 2 + k * deep / 6, (wide - 4.0, 0.2), 0.0, 0.14, LINE, False)
    for sign in (-1, 1):
        deck.box(0, sign * (deep / 2 + 0.4), (wide + 1.6, 0.8), -0.5, 0.45, LINE)
        deck.box(sign * (wide / 2 + 0.4), 0, (0.8, deep), -0.5, 0.45, LINE)
        for k in range(6):
            deck.box(sign * (wide / 2 + 1.4), -deep / 2 + (k + 0.5) * deep / 6, (0.9, 0.9), 0.0, 0.8, METAL)
    deck.steps(0, v - 3.6, 3, 24.0, CONCRETE, (0, 1))
    for k in range(-2, 3):
        deck.box(k * 4.0, -v + 2.0, (0.3, 3.5), 0.0, 2.3, LOCKER)


def build(frames):
    gym_frame, gym_size = frames["gym"]
    gym(gym_frame, gym_size)
    centre(*frames["centre"])
    pool(*frames["pool"])
