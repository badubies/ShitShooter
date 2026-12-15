import math
import random

import shitshooter_maps as maps

from nogales_kit import block, material, solid, text

STONE = material("gabion stone", (0.58, 0.55, 0.50))
RUST = material("steel rust", (0.34, 0.19, 0.13))
STUCCO = material("gate plaster", (0.95, 0.95, 0.93))
PEACH = material("shop plaster", (0.91, 0.62, 0.45))
GLASS = material("window paint", (0.16, 0.20, 0.26))
SHUTTER = material("door metal", (0.86, 0.86, 0.84))
AGAVE = material("agave paint", (0.36, 0.55, 0.40))
BRONZE = material("statue metal", (0.36, 0.26, 0.15))
DARK_STONE = material("gabion dark stone", (0.40, 0.36, 0.32))
LETTERS = material("letter paint", (0.90, 0.89, 0.84))
RED = material("bollard paint", (0.70, 0.12, 0.10))
WIRE = material("wire metal", (0.08, 0.08, 0.08))


def taper(gate, u, v, low, top, wide, narrow, paint, sides=8):
    step = math.tau / sides
    for k in range(sides):
        corners = []
        for z, radius in ((low, wide), (top, narrow)):
            for du, dv in ((0, 0), (math.cos(k * step), math.sin(k * step)),
                           (math.cos((k + 1) * step), math.sin((k + 1) * step)), (0, 0)):
                corners.append((*gate.at(u + du * radius, v + dv * radius), gate.floor + z))
        solid(corners, paint)


def pergola(gate):
    for v, deep in ((-0.2, 0.3), (3.2, 0.3)):
        gate.box(-0.5, v, (17.0, deep), 4.7, 5.6, RUST, False)
    for k in range(17):
        gate.box(-8.6 + k, 1.5, (0.18, 3.4), 5.35, 5.55, RUST, False)
    for u in (5.0, 6.4, 7.8):
        gate.box(u, 1.5, (0.4, 0.4), 4.2, 4.7, RUST, False)
    for u in range(-9, 8, 4):
        gate.box(u + 0.5, 3.2, (0.12, 0.12), 5.6, 8.6, RUST, False)
    gate.box(-0.5, 3.2, (16.0, 0.12), 8.5, 8.62, RUST, False)
    right = (math.cos(gate.angle), math.sin(gate.angle))
    out = (math.sin(gate.angle) * 0.2, -math.cos(gate.angle) * 0.2)
    text("ESTRELLAS NOGALENSES", gate.at(0.0, -0.2), right, out, gate.floor + 4.77, 0.11, LETTERS)


def gabion(gate):
    gate.box(-9.5, 5.0, (9.0, 8.0), -1.0, 8.4, STONE)
    for z in range(0, 9, 2):
        gate.box(-9.5, 0.95, (9.1, 0.12), z + 0.2, z + 0.35, RUST, False)
        gate.box(-4.95, 5.0, (0.12, 8.1), z + 0.2, z + 0.35, RUST, False)
    for k in range(7):
        gate.box(-14.0 + k * 1.5, 0.95, (0.15, 0.12), 0.0, 8.4, RUST, False)
    for k in range(6):
        gate.box(-4.95, 1.0 + k * 1.6, (0.12, 0.15), 0.0, 8.4, RUST, False)


def stones(gate):
    rng = random.Random(3)
    for row in range(14):
        for column in range(15):
            u = -13.7 + column * 0.6 + rng.uniform(-0.1, 0.1)
            z = 0.1 + row * 0.59 + rng.uniform(-0.08, 0.08)
            size = (rng.uniform(0.3, 0.55), 0.14)
            gate.box(u, 0.97, size, z, z + rng.uniform(0.25, 0.45), rng.choice((STONE, DARK_STONE)), False)


def tree(gate):
    spot = gate.at(11.0, 4.0)
    oak = maps.prop("oak", *spot)
    oak.scale = (1.8, 1.8, 1.8)
    block(spot, (1.2, 1.2))


def agave(gate, u, v, base):
    for du, dv in ((0, 0), (0.6, 0.1), (-0.6, -0.1), (0.1, 0.6), (-0.1, -0.6), (0.4, 0.4), (-0.4, -0.4)):
        low = [(u + du * 0.3 + a, v + dv * 0.3 + b) for a, b in ((-0.1, -0.1), (0.1, -0.1), (0.1, 0.1), (-0.1, 0.1))]
        tip = [(u + du * 1.4 + a, v + dv * 1.4 + b) for a, b in ((-0.02, -0.02), (0.02, -0.02), (0.02, 0.02), (-0.02, 0.02))]
        high = 1.3 if du == 0 and dv == 0 else 0.9
        solid([(*gate.at(*p), gate.floor + z) for ring, z in ((low, base), (tip, base + high)) for p in ring], AGAVE)


def planter(gate):
    gate.box(-9.5, -3.2, (9.4, 0.25), -1.0, 2.0, RUST)
    gate.box(-4.9, -1.2, (0.25, 4.2), -1.0, 2.0, RUST)
    gate.box(-9.5, -1.3, (9.0, 3.8), -1.0, 1.6, STONE)
    for u, v in ((-6.0, -2.4), (-8.5, -1.6)):
        agave(gate, u, v, 1.6)


def statue(gate):
    u, v = -12.0, -1.0
    taper(gate, u, v, 1.6, 4.4, 2.2, 1.2, STUCCO)
    for du, low, top in ((-0.35, 4.4, 5.4), (0.35, 4.9, 5.6)):
        gate.box(u + du, v, (0.25, 0.3), low, top, BRONZE, False)
    gate.box(u, v, (0.7, 0.45), 5.4, 6.4, BRONZE, False)
    gate.box(u, v, (0.38, 0.38), 6.45, 6.85, BRONZE, False)
    for du, low in ((-0.75, 6.0), (0.75, 5.6)):
        gate.box(u + du, v, (0.8, 0.18), low, low + 0.2, BRONZE, False)


def arched_wall(gate):
    door, half, spring = 7.3, 1.1, 2.2
    gate.wall((4.4, 0.0), (door - half, 0.0), 4.5, STUCCO, thick=0.7)
    gate.wall((door + half, 0.0), (9.4, 0.0), 4.5, STUCCO, thick=0.7)
    for k in range(10):
        u = -half + (k + 0.5) * half / 5
        head = spring + math.sqrt(half * half - u * u)
        gate.box(door + u, 0.0, (half / 5, 0.7), head, 4.5, STUCCO, False)
    for u in (4.6, 9.2):
        gate.wall((u, 0.0), (u, 3.2), 3.2, STUCCO, thick=0.4)
    gate.box(5.3, -0.42, (0.9, 0.1), 1.6, 2.4, RUST, False)


def pickets(gate):
    for k in range(40):
        gate.box(5.2, 4.0 + k * 0.5, (0.12, 0.28), -0.5, 1.9, SHUTTER, False)
    gate.box(5.25, 13.75, (0.1, 20.0), 1.3, 1.45, SHUTTER, False)
    block(gate.at(5.2, 13.75), (0.3, 20.0), gate.angle)


def shop(gate):
    u, v = 22.0, -1.0
    gate.box(u, v + 4.0, (14.0, 8.0), -1.0, 6.8, PEACH)
    gate.box(u, v + 4.0, (14.4, 8.4), 6.8, 7.1, PEACH, False)
    gate.box(u + 11.0, v + 6.0, (8.0, 6.0), -1.0, 3.8, PEACH)
    for du in (-4.5, -1.5, 1.5, 4.5):
        gate.box(u + du, v - 0.05, (1.4, 0.15), 4.0, 5.6, GLASS, False)
    for du, width in ((-4.0, 1.4), (1.0, 2.6), (9.0, 2.4), (13.0, 2.4)):
        front = v - 0.05 if du < 7 else v + 2.95
        gate.box(u + du, front, (width, 0.15), 0.0, 2.6, SHUTTER, False)


def wires(gate):
    for u in (-17.0, 16.0, 40.0):
        gate.box(u, -10.0, (0.35, 0.35), -1.0, 10.5, WIRE)
        gate.box(u, -10.0, (0.15, 2.4), 9.8, 9.95, WIRE, False)
    for dv, high in ((-1.0, 9.95), (0.0, 9.95), (1.0, 9.95), (0.4, 8.6), (-0.4, 7.9)):
        gate.box(11.5, -10.0 + dv, (57.0, 0.03), high, high + 0.03, WIRE, False)
    gate.box(12.0, -5.5, (0.22, 0.22), -0.5, 1.1, RED)


def build(gate):
    pergola(gate)
    gabion(gate)
    stones(gate)
    tree(gate)
    planter(gate)
    statue(gate)
    arched_wall(gate)
    pickets(gate)
    shop(gate)
    wires(gate)
