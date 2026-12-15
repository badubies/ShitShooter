import math

import shitshooter_maps as maps

from nogales_kit import block, material, solid

ALONG = (0.73, -0.68)
NORTH_END, COLUMN_END, SOUTH_END = -51.0, 36.0, 112.0
STREET_AT_V = -19.0

CONCRETE = material("freeway concrete", (0.72, 0.70, 0.66))
CREAM = material("freeway paint", (0.88, 0.80, 0.55))
ASPHALT = material("freeway asphalt", (0.22, 0.22, 0.23))
STEEL = material("truss metal", (0.55, 0.58, 0.58))
ORANGE = material("bollard orange paint", (0.90, 0.52, 0.12))
STONE = material("embankment stone", (0.62, 0.58, 0.52))
FIGURE = material("figure paint", (0.36, 0.18, 0.12))
MURAL = [material(f"mural paint {k}", rgb) for k, rgb in enumerate(
    ((0.16, 0.36, 0.68), (0.45, 0.70, 0.85), (0.86, 0.72, 0.50), (0.18, 0.52, 0.46), (0.80, 0.45, 0.35), (0.92, 0.92, 0.88)))]
RINGS = [material(f"ring paint {k}", rgb) for k, rgb in enumerate(
    ((0.05, 0.35, 0.75), (0.05, 0.05, 0.05), (0.82, 0.10, 0.12), (0.95, 0.75, 0.05), (0.05, 0.55, 0.22)))]


def span(road, a, b, v, width, low, top, paint, blocks=False):
    road.box((a + b) / 2, v, (b - a, width), low, top, paint, blocks)


def deck(road):
    span(road, NORTH_END, SOUTH_END, 0.0, 22.0, 6.8, 8.2, CONCRETE)
    span(road, NORTH_END, SOUTH_END, 0.0, 20.0, 8.2, 8.25, ASPHALT)
    span(road, NORTH_END, SOUTH_END, 0.0, 0.25, 8.25, 8.28, CREAM)
    for side in (-1, 1):
        span(road, NORTH_END, SOUTH_END, side * 11.1, 0.25, 7.0, 8.6, CREAM)
        span(road, NORTH_END, SOUTH_END, side * 10.9, 0.12, 9.4, 9.55, STEEL)
        for k in range(int((SOUTH_END - NORTH_END) / 3)):
            road.box(NORTH_END + 1.5 + k * 3.0, side * 10.9, (0.12, 0.12), 8.2, 9.5, STEEL, False)


def columns(road):
    u = NORTH_END + 6.0
    while u < COLUMN_END:
        road.box(u, 0.0, (1.8, 20.0), 5.8, 6.8, CONCRETE, False)
        for v in (-6.5, 6.5):
            road.box(u, v, (1.5, 1.5), -8.0, 5.8, CONCRETE)
        u += 17.0


def ring(road, u, z, paint):
    for k in range(18):
        angle = math.tau * k / 18
        road.box(u + math.cos(angle) * 0.62, -11.32, (0.24, 0.08), z + math.sin(angle) * 0.62 - 0.08,
                 z + math.sin(angle) * 0.62 + 0.08, paint, False)


def athlete(road, u):
    for du, width, low, top in ((0.0, 0.2, 7.55, 8.05), (0.0, 0.22, 8.15, 8.37), (-0.25, 0.14, 7.1, 7.6),
                                (0.25, 0.14, 7.25, 7.6), (-0.3, 0.45, 7.8, 7.92), (0.3, 0.45, 7.9, 8.02)):
        road.box(u + du, -11.32, (width, 0.08), low, top, FIGURE, False)


def decoration(road):
    for k, paint in enumerate(RINGS):
        ring(road, -12.0 + k * 0.72, 8.05 if k % 2 == 0 else 7.45, paint)
    for u in (-36.0, -30.0, -22.0, 6.0, 14.0, 24.0):
        athlete(road, u)


def car_park(road):
    for k in range(int((COLUMN_END - NORTH_END) / 2.5)):
        u = NORTH_END + 1.0 + k * 2.5
        road.box(u, -11.6, (0.1, 0.1), -1.0, 2.0, STEEL, False)
    for z in (0.5, 1.2, 1.95):
        span(road, NORTH_END, COLUMN_END, -11.6, 0.05, z, z + 0.05, STEEL)
    for k in range(14):
        u = NORTH_END + 8.0 + k * 5.5
        if abs((u - NORTH_END - 6.0) % 17.0) > 2.0:
            spot = road.at(u, -2.0)
            car = maps.prop("car", *spot, turn=90 * round(math.degrees(road.angle + math.pi / 2) / 90))
            car.location.z = road.floor
            block(spot, (3.0, 3.0))


def mural(road):
    span(road, COLUMN_END, SOUTH_END, 0.0, 20.0, -8.0, 6.8, CONCRETE, True)
    k = 0
    u = COLUMN_END
    while u < SOUTH_END - 4:
        for low, top, shift in ((0.0, 2.2, 0), (2.2, 4.0, 2), (4.0, 5.6, 4)):
            road.box(u + 2.0 + (shift % 3) * 0.5, -10.05, (4.0, 0.1 + shift * 0.01), low, top, MURAL[(k + shift) % 6], False)
        u, k = u + 4.0, k + 1


def walkway(road):
    span(road, COLUMN_END, SOUTH_END, -11.3, 2.6, 5.6, 5.9, STEEL)
    u = COLUMN_END + 2.0
    while u < SOUTH_END:
        road.box(u, -12.4, (0.18, 0.18), -1.0, 5.6, STEEL)
        for du in (-1.6, 1.6):
            ends = [(u - 0.08, 3.4), (u + 0.08, 3.4), (u + du + 0.08, 5.6), (u + du - 0.08, 5.6)]
            solid([(*road.at(a, v), road.floor + z) for v in (-12.5, -12.3) for a, z in ends], STEEL)
        road.box(u, -12.5, (0.1, 0.1), 5.9, 7.6, STEEL, False)
        u += 4.0
    for z in (6.6, 7.55):
        span(road, COLUMN_END, SOUTH_END, -12.5, 0.08, z, z + 0.08, STEEL)
    for k in range(9):
        road.box(COLUMN_END + 4.0 + k * 8.0, -13.8, (0.18, 0.18), -0.5, 1.1, ORANGE)


def embankment(road):
    a, b = COLUMN_END + 4.0, SOUTH_END - 6.0
    for v0, v1, top in ((-23.8, -25.0, 1.2), (-25.0, -31.0, 4.5)):
        ring_ = [(a, v0, -3.0), (b, v0, -3.0), (b, v1, -3.0), (a, v1, -3.0),
                 (a, v0, 1.0), (b, v0, 1.0), (b, v1, top), (a, v1, top)]
        solid([(*road.at(u, v), road.floor + z) for u, v, z in ring_], STONE)
    block(road.at((a + b) / 2, -27.5), (b - a, 7.0), road.angle)


def build(road):
    deck(road)
    columns(road)
    decoration(road)
    car_park(road)
    mural(road)
    walkway(road)
    embankment(road)
    maps.road([road.at(NORTH_END, STREET_AT_V), road.at(SOUTH_END, STREET_AT_V)], 9.0, True)
