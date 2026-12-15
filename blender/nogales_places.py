import math
import random

from nogales_kit import Frame, block, material, rbox, text

WHITE = material("white plaster", (0.93, 0.93, 0.91))
RED = material("stand red paint", (0.78, 0.09, 0.10))
MAROON = material("office plaster", (0.42, 0.10, 0.14))
ORANGE = material("grandstand plaster", (0.90, 0.52, 0.16))
BLACK = material("support metal", (0.07, 0.07, 0.08))
BLUE = material("hoop paint", (0.10, 0.30, 0.75))
GREEN = material("windscreen paint", (0.10, 0.42, 0.26))
YELLOW = material("curb paint", (0.95, 0.76, 0.10))
CONCRETE = material("frame concrete", (0.70, 0.68, 0.63))
ROCK = material("boulder rock", (0.55, 0.45, 0.36))
TRUNK = material("palm wood", (0.42, 0.31, 0.20))
FROND = material("palm paint", (0.20, 0.44, 0.18))
PLASTIC = material("plastic red paint", (0.85, 0.12, 0.10))
BARREL = material("barrel metal", (0.16, 0.30, 0.55))
RUSTY = material("barrel rust", (0.36, 0.15, 0.10))
BANNER = material("banner paint", (0.45, 0.20, 0.60))
MURAL = [material(f"mural paint {k}", rgb) for k, rgb in enumerate(
    ((0.16, 0.36, 0.68), (0.45, 0.70, 0.85), (0.94, 0.70, 0.20), (0.18, 0.52, 0.46), (0.80, 0.30, 0.35), (0.55, 0.28, 0.62)))]


def mural(frame, face, start, end, low, top, gaps=()):
    rng = random.Random(int(abs(face) * 10 + end))
    u = start
    while u < end - 0.5:
        wide = min(rng.uniform(1.4, 3.2), end - u)
        middle = u + wide / 2
        if all(abs(middle - at) > half + wide / 2 for at, half in gaps):
            split = rng.uniform(low + 0.8, top - 0.8)
            for a, b in ((low, split), (split, top)):
                frame.box(middle, face, (wide, 0.08), a, b, rng.choice(MURAL), False)
        u += wide


def braces(frame, face, start, end, top, step=7.0):
    u = start
    while u < end:
        a, b = frame.at(u, face * 1.14), frame.at(u + 3.0, face)
        rbox(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, frame.floor + top / 2),
             (math.dist(a, b) + 0.001, 0.25, 0.25), math.atan2(b[1] - a[1], b[0] - a[0]), math.atan2(top, math.dist(a, b)), 0.0,
             WHITE, False, length=math.hypot(top, math.dist(a, b)))
        u += step


def palm(spot, floor, tall=6.0):
    for k in range(int(tall)):
        rbox((spot[0], spot[1], floor + k + 0.5), (0.5 - k * 0.02, 0.5 - k * 0.02, 1.05), k * 0.6, 0.0, 0.0, TRUNK, k == 0)
    for k in range(7):
        angle = math.tau * k / 7
        rbox((spot[0] + math.cos(angle) * 1.5, spot[1] + math.sin(angle) * 1.5, floor + tall + 0.1),
             (3.2, 0.7, 0.08), angle, -0.35, 0.0, FROND, False)


def picnic(frame, u, v):
    frame.box(u, v, (2.4, 0.9), 0.75, 0.85, WHITE, False)
    for side in (-0.95, 0.95):
        frame.box(u, v + side, (2.4, 0.35), 0.4, 0.48, WHITE, False)
    for du in (-0.9, 0.9):
        frame.box(u + du, v, (0.12, 2.2), 0.0, 0.42, WHITE)
        frame.box(u + du, v, (0.12, 0.12), 0.42, 0.75, WHITE, False)


def kiosk(frame):
    frame.slab(0, 0, (7.0, 5.0), 0.08, CONCRETE)
    frame.shell((7.0, 5.0), 3.2, WHITE, ([(3.5, 4.0, 1.1, 2.3)], [(2.5, 1.4, 0, 2.3)], [(3.5, 1.6, 0, 2.3)], []))
    frame.box(0, 0, (7.6, 5.6), 3.2, 3.45, GREEN, False)
    frame.box(0, -3.4, (7.0, 1.6), 2.5, 2.6, WHITE, False)
    frame.box(0, -2.75, (7.4, 0.15), 3.45, 4.5, WHITE, False)
    right = (math.cos(frame.angle), math.sin(frame.angle))
    out = (math.sin(frame.angle) * 0.15, -math.cos(frame.angle) * 0.15)
    text("CAFETERIA", frame.at(0, -2.75), right, out, frame.floor + 3.98, 0.07, RED)
    text("EL CUBANO", frame.at(0, -2.75), right, out, frame.floor + 3.48, 0.07, BLACK)
    for u, v in ((-4.0, -5.0), (0.0, -6.0), (4.0, -5.0)):
        frame.box(u, v, (0.9, 0.9), 0.72, 0.8, PLASTIC, False)
        frame.box(u, v, (0.15, 0.15), 0.0, 0.72, PLASTIC)
        for side in (-0.8, 0.8):
            frame.box(u + side, v, (0.45, 0.45), 0.0, 0.45, PLASTIC)
    for k in range(5):
        frame.box(5.0 + k * 0.8, -1.0 + (k % 2) * 0.6, (0.7, 0.7), 0.0, 1.0, BARREL)
    frame.box(-6.0, -3.0, (1.6, 0.5), 0.0, 1.5, MAROON)


def office(frame):
    size = (22.0, 10.0)
    frame.slab(0, 0, size, 0.1, CONCRETE)
    doors = [(5.0, 1.8, 0, 2.6), (11.0, 2.4, 0, 2.8), (17.0, 1.8, 0, 2.6)]
    frame.shell(size, 3.4, WHITE, (doors, [(5.0, 1.8, 0, 2.6)], doors, [(5.0, 1.8, 0, 2.6)]))
    frame.box(0, 0, (22.6, 10.6), 3.4, 3.7, WHITE, False)
    for side, holes in enumerate((((-11, -5), (11, -5)), ((11, -5), (11, 5)), ((11, 5), (-11, 5)), ((-11, 5), (-11, -5)))):
        width = math.dist(*holes)
        windows = [(width * k / 4, 2.0, 4.6, 5.8) for k in (1, 2, 3)]
        frame.wall(holes[0], holes[1], 6.6, MAROON, windows, 0.4, 3.7)
    frame.stairs(-10.0, -6.4, 3.7, 2.2, CONCRETE, (1, 0))
    for u in (-11.0, -3.6, 3.6, 11.0):
        frame.box(u, -5.3, (0.5, 0.5), 0.0, 6.6, MAROON)


def unfinished(frame):
    wide, deep = 32.0, 14.0
    frame.slab(0, 0, (wide, deep), 0.1, CONCRETE)
    for level in (3.6, 7.2):
        frame.box(0, 1.5, (wide, deep - 3.0), level - 0.35, level, CONCRETE, False)
    for k in range(6):
        for v in (-4.8, 1.5, 6.6):
            frame.box(-wide / 2 + 0.4 + k * (wide - 0.8) / 5, v, (0.5, 0.5), -0.5, 7.2, CONCRETE)
    frame.stairs(-12.0, -6.2, 3.6, 2.4, CONCRETE, (1, 0))
    frame.box(-6.0, -5.6, (3.0, 2.4), 3.25, 3.6, CONCRETE, False)
    frame.stairs(2.0, 0.0, 3.6, 2.2, CONCRETE, (1, 0))
    for u, width in ((-12.0, 5.0), (0.0, 7.0), (11.0, 4.0)):
        frame.box(u, 6.6, (width, 0.3), 0.0, 1.3, CONCRETE)
    frame.box(6.0, 3.0, (14.0, 7.0), 7.2, 10.2, WHITE, False)


def grandstand_wall(track, back):
    track.box(0, back, (80.0, 0.3), 3.6, 7.9, WHITE)
    right = (-math.cos(track.angle), -math.sin(track.angle))
    out = (-math.sin(track.angle) * 0.25, math.cos(track.angle) * 0.25)
    text("NOGALES", track.at(0, back), right, out, track.floor + 4.6, 0.42, RED)
    for u in (-13.5, 13.5):
        for row in range(8):
            track.box(u, back + 7.5 - row * 0.9, (2.6, 0.92), 0.45 * (row + 1), 0.45 * (row + 1) + 0.04, RED, False)


def light_tower(spot, floor, tall=18.0):
    rbox((spot[0], spot[1], floor + tall / 2), (0.45, 0.45, tall), 0.0, 0.0, 0.0, BLACK, True)
    rbox((spot[0], spot[1], floor + tall + 0.4), (2.6, 0.5, 0.9), 0.6, 0.0, 0.0, WHITE, False)


def fast_pitch(frame, size):
    u, v = size[0] / 2, size[1] / 2
    for sign in (-1, 1):
        for start in range(int(-u), int(u) - 7, 11):
            frame.box(start + 4.0, sign * v, (8.0, 0.3), -0.5, 1.2, ORANGE)
    frame.box(u, 0, (0.6, v * 1.6), -0.5, 3.2, WHITE)
    frame.box(u, 0, (0.7, 4.0), 0.0, 2.2, ORANGE, False)
    frame.steps(0, v + 1.2, 3, 16.0, CONCRETE, (0, 1))


def painted_court(frame, size):
    faded = [material(f"faded court paint {k}", rgb) for k, rgb in
             enumerate(((0.40, 0.56, 0.46), (0.72, 0.46, 0.30), (0.36, 0.46, 0.62)))]
    for du, dv, width, depth, pick in ((0, 0, 30.0, 17.0, 0), (-12.0, 0, 6.0, 6.0, 1), (12.0, 0, 6.0, 6.0, 1), (0, 0, 7.0, 7.0, 2)):
        frame.box(du, dv, (width, depth), 0.0, 0.085 + pick * 0.004, faded[pick], False)
    for u in (-18.0, 18.0):
        for k in range(8):
            frame.box(u + math.copysign(k * k * 0.04, -u), 0, (0.28, 0.28), k * 0.4, k * 0.4 + 0.45, BLUE, k < 3)
    for k in range(int(size[0])):
        u = -size[0] / 2 + k + 0.5
        frame.box(u, -size[1] / 2, (0.18, 0.12), 0.0, 1.5, WHITE, False)
        frame.box(u, -size[1] / 2, (1.0, 0.2), 0.0, 0.35 + 0.15 * abs(math.sin(k * 0.8)), GREEN, False)
    block(frame.at(0, -size[1] / 2), (size[0], 0.2), frame.angle)
    for u in (-10.0, -2.0, 8.0):
        picnic(frame, u, size[1] / 2 + 3.0)
        palm(frame.at(u + 4.0, size[1] / 2 + 4.0), frame.floor)
    for u, v in ((19.0, 9.0), (-19.0, -8.0)):
        rbox((*frame.at(u, v), frame.floor + 0.6), (2.2, 1.7, 1.4), 0.7, 0.2, 0.15, ROCK, True)


def bin_and_lamp(spot, floor):
    rbox((spot[0], spot[1], floor + 0.6), (0.8, 0.8, 1.2), 0.4, 0.0, 0.0, RUSTY, True)
    rbox((spot[0] + 2.0, spot[1], floor + 3.0), (0.2, 0.2, 6.0), 0.0, 0.0, 0.0, BLACK, False)
    rbox((spot[0] + 2.45, spot[1], floor + 4.8), (0.7, 0.06, 1.6), 0.0, 0.0, 0.0, BANNER, False)


def drive_edges(points, height, width):
    travelled = 0.0
    for a, b in zip(points[1:], points[2:]):
        length = math.dist(a, b)
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        side = (-math.sin(angle), math.cos(angle))
        for sign in (-1, 1):
            middle = ((a[0] + b[0]) / 2 + side[0] * sign * width, (a[1] + b[1]) / 2 + side[1] * sign * width)
            rbox((*middle, height(*middle) + 0.05), (length, 0.3, 0.3), angle, 0.0, 0.0, YELLOW, False)
        travelled = zigzag(a, b, angle, side, height, width + 2.6, travelled)


def zigzag(a, b, angle, side, height, away, travelled):
    length = math.dist(a, b)
    for k in range(int(length / 1.2)):
        t = (k + 0.5) * 1.2 / length
        spot = (a[0] + (b[0] - a[0]) * t - side[0] * away, a[1] + (b[1] - a[1]) * t - side[1] * away)
        travelled += 1
        if travelled % 14 < 10:
            floor = height(*spot)
            rbox((*spot, floor + 0.8), (1.2, 0.3, 2.0), angle, 0.0, 0.0, WHITE, True)
            rbox((*spot, floor + 1.95), (0.5, 0.3, 0.5), angle, math.pi / 4, 0.0, WHITE, False)
    return travelled


def stadium_back(corner, first, second, floor):
    back = -(first + second).normalized()
    middle = math.atan2(back.y, back.x)
    for part in range(-7, 8):
        angle = middle + math.radians(part * 10.0)
        spot = (corner.x + math.cos(angle) * 19.6, corner.y + math.sin(angle) * 19.6)
        if part % 5:
            rbox((*spot, floor + 2.6), (0.35, 3.5, 2.6), angle, 0.0, 0.0, ORANGE, True)
            rbox((*spot, floor + 4.6), (0.3, 3.5, 1.4), angle, 0.0, 0.0, WHITE, True)
        foot = (corner.x + math.cos(angle) * 22.0, corner.y + math.sin(angle) * 22.0)
        rbox((*foot, floor + 3.0), (0.35, 0.35, 7.0), angle, -0.42, 0.0, BLACK, False)


def frame_at(spot, degrees, height):
    return Frame(spot, math.radians(degrees), height(*spot))
