import math
import random

import bpy

from nogales_kit import block, clear, material, rbox

OLIVE = material("heli paint", (0.24, 0.29, 0.18))
SOOT = material("burnt metal", (0.10, 0.09, 0.08))
RUSTY = material("burnt rust", (0.34, 0.17, 0.10))
GLASS = material("cockpit paint", (0.12, 0.20, 0.26))
SAND = material("sandbag paint", (0.66, 0.56, 0.38))
CONCRETE = material("barrier concrete", (0.62, 0.61, 0.58))
BRICK = material("broken brick", (0.60, 0.33, 0.24))
WHITE = material("truck paint", (0.90, 0.90, 0.88))
DIRT = material("crater ground", (0.30, 0.22, 0.14))
FLAME = material("flame paint", (1.0, 0.45, 0.08))

rng = random.Random(11)


def part(origin, yaw, offset, size, paint, pitch=0.0, roll=0.0, blocks=True):
    c, s = math.cos(yaw), math.sin(yaw)
    at = (origin[0] + offset[0] * c - offset[1] * s, origin[1] + offset[0] * s + offset[1] * c, origin[2] + offset[2])
    rbox(at, size, yaw, pitch, roll, paint, blocks)


def fire(spot, floor, size=1.0):
    light = bpy.data.lights.new("fire", "POINT")
    light.energy, light.color = 900.0 * size, (1.0, 0.45, 0.12)
    light.use_custom_distance, light.cutoff_distance = True, 14.0
    lamp = bpy.data.objects.new("fire", light)
    lamp.location = (spot[0], spot[1], floor + 1.6)
    bpy.context.scene.collection.objects.link(lamp)
    for k in range(4):
        rbox((spot[0] + rng.uniform(-0.6, 0.6) * size, spot[1] + rng.uniform(-0.6, 0.6) * size, floor + 0.35 * size),
             (0.3 * size, 0.3 * size, 0.7 * size), rng.uniform(0, 3), 0.3, 0.3, FLAME, False)
    smoke = bpy.data.objects.new("steam", None)
    smoke.location = (spot[0], spot[1], floor)
    smoke.scale = (size * 1.6,) * 3
    bpy.context.scene.collection.objects.link(smoke)


def helicopter(spot, floor, yaw):
    base = (spot[0], spot[1], floor)
    for offset, size, paint, pitch, roll in (
            ((0.0, 0.0, 1.5), (6.5, 2.8, 2.4), OLIVE, 0.06, 0.22),
            ((3.9, 0.1, 1.2), (2.0, 2.2, 1.6), GLASS, 0.25, 0.22),
            ((-5.8, -0.3, 2.0), (5.5, 0.8, 0.8), OLIVE, -0.14, 0.0),
            ((-11.5, 2.2, 0.4), (4.5, 0.7, 0.7), SOOT, 0.04, 0.3),
            ((-13.6, 2.6, 1.2), (1.2, 0.2, 2.4), OLIVE, 0.5, 0.2),
            ((0.0, 0.2, 3.0), (2.4, 1.6, 0.7), SOOT, 0.0, 0.2),
            ((0.0, 0.3, 3.6), (0.5, 0.5, 0.8), SOOT, 0.2, 0.0)):
        part(base, yaw, offset, size, paint, pitch, roll)
    part(base, yaw, (3.2, 3.6, 0.7), (8.0, 0.55, 0.12), SOOT, -0.16, 0.0, False)
    part(base, yaw, (-3.0, -4.4, 1.1), (7.5, 0.55, 0.12), SOOT, 0.2, 0.0, False)
    part(base, yaw, (1.0, -7.5, 0.1), (5.0, 0.55, 0.12), SOOT, 0.0, 0.0, False)
    for side in (-1.6, 1.6):
        part(base, yaw, (0.5, side, 0.25), (5.0, 0.2, 0.2), SOOT, 0.0, 0.0)
    for k in range(34):
        angle, reach = rng.uniform(0, math.tau), rng.uniform(4.0, 17.0)
        size = (rng.uniform(0.3, 2.2), rng.uniform(0.3, 1.3), rng.uniform(0.1, 0.9))
        part(base, 0.0, (math.cos(angle) * reach, math.sin(angle) * reach, size[2] * 0.3), size,
             rng.choice((OLIVE, SOOT, RUSTY)), rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4), False)
    fire((spot[0] - 1.0, spot[1] + 2.4), floor, 1.6)
    fire((spot[0] - 10.0, spot[1] + 1.0), floor, 1.0)


def car(spot, floor, yaw, roll, paint):
    base = (spot[0], spot[1], floor)
    over = abs(roll) > 2.0
    lift = 1.3 if over else 0.75
    part(base, yaw, (0.0, 0.0, lift), (4.4, 1.9, 0.8), paint, 0.0, roll)
    part(base, yaw, (-0.3, 0.0, 0.45 if over else 1.45), (2.3, 1.75, 0.7), SOOT, 0.0, roll)
    for dx in (-1.45, 1.45):
        for dy in (-0.95, 0.95):
            part(base, yaw, (dx, dy, 1.8 if over else 0.35), (0.75, 0.3, 0.7), SOOT, 0.0, roll, False)


def food_truck(spot, floor, yaw):
    base = (spot[0], spot[1], floor)
    part(base, yaw, (-0.8, 0.0, 1.9), (4.6, 2.3, 2.3), WHITE)
    part(base, yaw, (2.6, 0.0, 1.3), (1.9, 2.2, 1.6), RUSTY)
    part(base, yaw, (-0.8, -1.3, 2.9), (3.6, 1.0, 0.08), BRICK, 0.0, 0.3, False)
    part(base, yaw, (-0.8, -1.17, 2.0), (3.0, 0.06, 0.9), SOOT, 0.0, 0.0, False)
    for dx in (-2.4, 2.4):
        for dy in (-1.1, 1.1):
            part(base, yaw, (dx, dy, 0.45), (0.9, 0.35, 0.9), SOOT, 0.0, 0.0, False)


def sandbags(spot, floor, yaw, bend=True):
    base = (spot[0], spot[1], floor)
    for row, (width, shift) in enumerate(((2.3, 0.0), (2.0, 0.2), (1.7, -0.15))):
        for side in (-1, 1):
            part(base, yaw, (side * width / 2 + shift, 0.0, 0.22 + row * 0.4), (width - 0.06, 0.6 - row * 0.06, 0.4), SAND,
                 0.0, rng.uniform(-0.05, 0.05), False)
    block(spot, (4.4, 0.6), yaw)
    if bend:
        part(base, yaw, (-2.2, 0.9, 0.6), (0.6, 1.8, 1.2), SAND)


def barrier(spot, floor, yaw, tipped=0.0):
    base = (spot[0], spot[1], floor)
    part(base, yaw, (0.0, 0.0, 0.2), (3.0, 0.8, 0.4), CONCRETE, 0.0, tipped)
    part(base, yaw, (0.0, 0.0, 0.85), (3.0, 0.35, 0.95), CONCRETE, 0.0, tipped)


def broken_wall(spot, floor, yaw):
    base = (spot[0], spot[1], floor)
    paint = rng.choice((BRICK, CONCRETE))
    offset = -3.0
    while offset < 3.0:
        width, tall = rng.uniform(0.8, 1.7), rng.uniform(0.7, 2.6)
        part(base, yaw, (offset + width / 2, 0.0, tall / 2 - 0.2), (width, 0.5, tall), paint)
        offset += width
    for _ in range(2):
        part(base, yaw, (rng.uniform(-3, 3), rng.uniform(0.6, 1.8), 0.15), (rng.uniform(0.3, 0.8), 0.4, 0.3), paint,
             rng.uniform(-0.5, 0.5), 0.0, False)


def burnt_car(spot, floor, yaw):
    car(spot, floor, yaw, rng.choice((0.0, 0.0, math.pi, math.pi / 2)), rng.choice((SOOT, RUSTY)))


def scatter(places, height, allowed, step=15.0, room=6.0):
    kinds = (sandbags, broken_wall, barrier, burnt_car, sandbags, broken_wall)
    x0, y0, x1, y1 = places
    made = 0
    for i in range(int((x1 - x0) / step)):
        for j in range(int((y1 - y0) / step)):
            spot = (x0 + i * step + rng.uniform(-3.5, 3.5) + (j % 2) * step / 2, y0 + j * step + rng.uniform(-3.5, 3.5))
            if allowed(spot) and clear(*spot, room):
                kinds[made % len(kinds)](spot, height(*spot), rng.uniform(0, math.pi))
                made += 1
    return made


def barricade(point, direction, floor, side):
    yaw = math.atan2(direction[1], direction[0]) + math.pi / 2
    across = (math.cos(yaw), math.sin(yaw))
    for k, offset in enumerate((2.6, 5.6)):
        spot = (point[0] + across[0] * offset * side, point[1] + across[1] * offset * side)
        barrier(spot, floor, yaw, 0.0 if k else 0.1)
    other = (point[0] - across[0] * 3.6 * side + direction[0] * 3.5, point[1] - across[1] * 3.6 * side + direction[1] * 3.5)
    sandbags(other, floor, yaw, False)


def crater_dirt(spot, height):
    for k in range(11):
        angle = math.tau * k / 11 + rng.uniform(-0.2, 0.2)
        at = (spot[0] + math.cos(angle) * 4.6, spot[1] + math.sin(angle) * 4.6)
        rbox((*at, height(*at) + 0.1), (rng.uniform(0.7, 1.6), rng.uniform(0.5, 1.0), 0.5), angle + 1.6,
             rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), DIRT, False)
