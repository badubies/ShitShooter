import math

import shitshooter_maps as maps

from nogales_kit import block, clear, material, solid

CONCRETE = material("stand concrete", (0.66, 0.66, 0.62))
PIPE = material("pipe paint", (0.86, 0.85, 0.80))
POLE = material("light pole metal", (0.30, 0.22, 0.18))
LAMP = material("lamp head metal", (0.92, 0.92, 0.86))
FOUL = material("foul pole paint", (0.95, 0.80, 0.10))
CHALK = material("chalk paint", (0.93, 0.93, 0.88))
SCREEN = material("windscreen paint", (0.10, 0.42, 0.26))
MESH = material("fence metal", (0.20, 0.30, 0.26))


EDGE = 226.0


class Diamond:
    def __init__(self, corner, first, second, height):
        self.corner, self.first, self.second, self.height = corner, first, second, height
        middle = (first + second).normalized()
        self.angle = math.atan2(middle.y, middle.x)

    def spot(self, a, b=0.0):
        x = self.corner.x + self.first.x * a + self.second.x * b
        y = self.corner.y + self.first.y * a + self.second.y * b
        return x, y

    def box(self, at, size, angle, low, top, paint, blocks=True):
        if max(abs(at[0]), abs(at[1])) + max(size) / 2 > EDGE:
            return
        floor = self.height(*at)
        corners = []
        for z in (low, top):
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                dx, dy = sx * size[0] / 2, sy * size[1] / 2
                c, s = math.cos(angle), math.sin(angle)
                corners.append((at[0] + dx * c - dy * s, at[1] + dx * s + dy * c, floor + z))
        solid(corners, paint)
        if blocks:
            block(at, size, angle)


def chalk(diamond):
    for along in (diamond.first, diamond.second):
        angle = math.atan2(along.y, along.x)
        for k in range(12):
            at = (diamond.corner.x + along.x * (2.5 + k * 5.0), diamond.corner.y + along.y * (2.5 + k * 5.0))
            diamond.box(at, (5.0, 0.18), angle, -0.4, 0.07, CHALK, False)


def pipe_gate(diamond, a):
    along = diamond.first
    angle = math.atan2(along.y, along.x)
    out = -(diamond.second - along * diamond.second.dot(along)).normalized()
    for k in range(-14, 15):
        if abs(k) < 2:
            continue
        at = (diamond.corner.x + along.x * (a + k * 0.45) + out.x * 3.0, diamond.corner.y + along.y * (a + k * 0.45) + out.y * 3.0)
        diamond.box(at, (0.1, 0.1), angle, -0.5, 1.1, PIPE, False)
    for side in (-1, 1):
        for z in (0.2, 1.05):
            at = (diamond.corner.x + along.x * (a + side * 3.6) + out.x * 3.0, diamond.corner.y + along.y * (a + side * 3.6) + out.y * 3.0)
            diamond.box(at, (5.6, 0.14), angle, z, z + 0.12, PIPE, z > 0.5)


def light_poles(diamond, reach):
    for a, b in ((reach * 0.45, -9.0), (-9.0, reach * 0.45), (reach, reach * 0.35), (reach * 0.35, reach)):
        at = diamond.spot(a, b)
        diamond.box(at, (0.45, 0.45), 0.0, -1.0, 16.0, POLE)
        diamond.box(at, (2.4, 0.5), diamond.angle + math.pi / 2, 16.0, 17.0, LAMP, False)


def bleachers(diamond, along, other):
    angle = math.atan2(along.y, along.x)
    out = -(other - along * other.dot(along)).normalized()
    for row in range(5):
        at = (diamond.corner.x + along.x * 37.0 + out.x * (6.0 + row * 0.9), diamond.corner.y + along.y * 37.0 + out.y * (6.0 + row * 0.9))
        diamond.box(at, (14.0, 0.9), angle, -1.0, 0.45 * (row + 1), CONCRETE)


def windscreen(diamond, reach):
    along = diamond.second
    angle = math.atan2(along.y, along.x)
    out = -(diamond.first - along * diamond.first.dot(along)).normalized()
    for k in range(8):
        a = 30.0 + k * 6.0
        at = (diamond.corner.x + along.x * a + out.x * 11.0, diamond.corner.y + along.y * a + out.y * 11.0)
        diamond.box(at, (6.0, 0.5), angle, -1.0, 2.6, CONCRETE)
        diamond.box(at, (6.0, 0.2), angle, 2.6, 4.4, SCREEN, False)


def eucalyptus(diamond, reach):
    for k in range(9):
        at = diamond.spot(-7.0 - (k % 2) * 3.0, 14.0 + k * 6.0)
        if clear(*at, 1.5):
            tree = maps.prop("birch", *at, turn=40 * k)
            tree.scale = (1.7, 1.7, 1.7)
            block(at, (1.0, 1.0))


def dirt_field(diamond, reach):
    chalk(diamond)
    light_poles(diamond, reach)
    bleachers(diamond, diamond.first, diamond.second)
    pipe_gate(diamond, reach * 0.55)
    eucalyptus(diamond, reach)


def main_field(diamond, reach):
    chalk(diamond)
    light_poles(diamond, reach)
    windscreen(diamond, reach)
