import json
import math
import os
import random
import sys

import bpy
import zstandard
from mathutils import Vector

ROOT = sys.argv[sys.argv.index("--") + 1]
sys.path.insert(0, os.path.join(ROOT, "blender"))
import nogales_entrance  # noqa: E402
import nogales_extra as extra  # noqa: E402
import nogales_fields  # noqa: E402
import nogales_freeway  # noqa: E402
import nogales_places as places  # noqa: E402
import nogales_war as war  # noqa: E402
import nogales_rooms  # noqa: E402
import nogales_sites as sites  # noqa: E402
import shitshooter_maps as maps  # noqa: E402
from nogales_kit import Frame, block, box, clear, material, text, turned  # noqa: E402

NAME = "Unidad Deportiva Nogales"
ORIGIN = (-65.0, 40.0)
SIDE = 460.0
PLAY_X, PLAY_Y = 200.0, 222.0
STREET_WIDTH = 9.0
STREET = [(66, 218), (45, 201), (27, 193), (8, 191), (-6, 192), (-23, 188), (-47, 174), (-68, 144), (-80, 106), (-92, 85),
          (-108, 70), (-127, 39), (-133, 12), (-137, -10)]
ROADS = {"footway": (2.4, False), "service": (3.5, True), "residential": (5.0, True), "unclassified": (5.0, True),
         "tertiary": (6.0, True), "secondary": (7.0, True), "secondary_link": (5.0, True), }

rng = random.Random(7)

with open(os.path.join(ROOT, "blender", "nogales_data.json"), encoding="utf-8") as file:
    DATA = json.load(file)


def local(points):
    return [(x - ORIGIN[0], y - ORIGIN[1]) for x, y in points]


WAYS = [dict(way, points=local(way["points"])) for way in DATA["ways"]]
BY_ID = {way["id"]: way for way in WAYS}
OUTLINE = BY_ID[DATA["park"]]["points"]
STREET_AT = local(STREET)


def of(kind, type_, sport=None):
    return [w for w in WAYS if w["kind"] == kind and w["type"] == type_ and (sport is None or w["sport"] == sport)]


def edges(points):
    return list(zip(points, points[1:]))


def segment_distance(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    length = ax * ax + ay * ay
    t = 0.0 if length == 0 else min(max(((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / length, 0.0), 1.0)
    return math.hypot(p[0] - a[0] - ax * t, p[1] - a[1] - ay * t)


def line_distance(p, points):
    return min(segment_distance(p, a, b) for a, b in edges(points))


def inside(p, points):
    hit = False
    for (ax, ay), (bx, by) in edges(points):
        if (ay > p[1]) != (by > p[1]) and p[0] < ax + (p[1] - ay) / (by - ay) * (bx - ax):
            hit = not hit
    return hit


def outside_distance(p, points):
    return 0.0 if inside(p, points) else line_distance(p, points)


class Rect:
    def __init__(self, points):
        area = None
        for (ax, ay), (bx, by) in edges(points):
            angle = math.atan2(by - ay, bx - ax)
            local_points = [turned(x, y, -angle) for x, y in points]
            xs, ys = [p[0] for p in local_points], [p[1] for p in local_points]
            size = (max(xs) - min(xs), max(ys) - min(ys))
            if area is None or size[0] * size[1] < area:
                area = size[0] * size[1]
                self.angle, self.size = angle, size
                self.center = turned((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, angle)
        if self.size[1] > self.size[0]:
            self.angle += math.pi / 2
            self.size = (self.size[1], self.size[0])
        self.angle = (self.angle + math.pi / 2) % math.pi - math.pi / 2

    def at(self, along, across):
        x, y = turned(along, across, self.angle)
        return self.center[0] + x, self.center[1] + y


GYM = Rect(BY_ID[931891562]["points"])
CENTRE = Rect(BY_ID[477968358]["points"])
POOL = Rect(BY_ID[477968357]["points"])
TRACK = BY_ID[612339249]
TRACK_RECT = Rect(TRACK["points"])
COURTS = [Rect(BY_ID[i]["points"]) for i in (477968359, 1573505334, 1573505333)]
PITCHES = of("leisure", "pitch")
GRIDIRON, TURF_PITCH = 477968356, 1573505332
MAIN_FIELD = 477968353


class LOT:
    center = local([(-125, 34)])[0]
    angle = math.radians(62.0)
    size = (68.0, 30.0)


def raw_height(x, y):
    grid = DATA["elevation"]
    heights, step, origin = grid["heights"], grid["step"], grid["origin"]
    i = min(max((x + ORIGIN[0] - origin) / step, 0.0), len(heights) - 1.001)
    j = min(max((y + ORIGIN[1] - origin) / step, 0.0), len(heights) - 1.001)
    a, b = int(i), int(j)
    u, v = i - a, j - b
    top = heights[b][a] * (1 - u) + heights[b][a + 1] * u
    low = heights[b + 1][a] * (1 - u) + heights[b + 1][a + 1] * u
    return top * (1 - v) + low * v


BASE_HEIGHT = raw_height(*GYM.center)


def smooth_height(x, y):
    around = [(dx, dy) for dx in (-16, 0, 16) for dy in (-16, 0, 16)]
    return sum(raw_height(x + dx, y + dy) for dx, dy in around) / len(around) - BASE_HEIGHT


def corners(rect, margin):
    u, v = rect.size[0] / 2 + margin, rect.size[1] / 2 + margin
    return [rect.at(a, b) for a, b in ((-u, -v), (u, -v), (u, v), (-u, v), (-u, -v))]


def site(points, center):
    samples = points[:-1] + [center] * 3
    return points, center, sum(smooth_height(x, y) for x, y in samples) / len(samples)


SITES = [site(corners(TRACK_RECT, 16.0), TRACK_RECT.center)]
SITES += [site(w["points"], Rect(w["points"]).center) for w in PITCHES if w["sport"] == "soccer"]
SITES += [site(corners(r, 5.0), r.center) for r in [*COURTS, CENTRE, POOL, GYM]]
ENTRANCE_AT = STREET_AT[1]
SITES.append(site([(ENTRANCE_AT[0] + a, ENTRANCE_AT[1] + b) for a, b in ((-18, -18), (18, -18), (18, 18), (-18, 18), (-18, -18))], ENTRANCE_AT))


def height(x, y):
    h = smooth_height(x, y)
    for points, center, level in SITES:
        if math.hypot(x - center[0], y - center[1]) > 150:
            continue
        h += (level - h) * (1.0 - maps.smoothstep(0.0, 14.0, outside_distance((x, y), points)))
    return h


def ravine_color(p):
    return (0.62, 0.32, 0.20) if line_distance(p, local(RAVINE)) < 9.0 else None


def earth_color(p):
    if math.dist(p, local([(-2, 148)])[0]) < 34.0 or math.dist(p, ENTRANCE_AT) < 24.0:
        return (0.66, 0.55, 0.40)
    if math.dist(p, local([(152, 72)])[0]) < 46.0 or math.dist(p, local([(128, 140)])[0]) < 26.0:
        return (0.66, 0.30, 0.18)
    if inside(p, zone(PLAZA_AT, PLAZA_SIZE, 0.0)):
        return (0.66, 0.66, 0.62)
    for way in of("leisure", "playground"):
        if inside(p, way["points"]):
            return (0.72, 0.61, 0.38)
    du, dv = turned(p[0] - LOT.center[0], p[1] - LOT.center[1], -LOT.angle)
    if abs(du) < LOT.size[0] / 2 and abs(dv) < LOT.size[1] / 2:
        return (0.30, 0.30, 0.31)
    return None


def ground_color(p):
    if line_distance(p, STREET_AT) < STREET_WIDTH / 2 + 3.0:
        return (0.66, 0.64, 0.60)
    if line_distance(p, TRACK["points"]) < 5.0:
        return (0.68, 0.26, 0.17)
    for way in PITCHES:
        if inside(p, way["points"]):
            return pitch_color(p, way)
    return ravine_color(p) or earth_color(p)


def pitch_color(p, way):
    rect = Rect(way["points"])
    along = turned(p[0] - rect.center[0], p[1] - rect.center[1], -rect.angle)[0]
    if way["sport"] == "soccer" or way["id"] == TURF_PITCH:
        return (0.24, 0.46, 0.16) if int(along // 9) % 2 else (0.30, 0.53, 0.20)
    if way["id"] == MAIN_FIELD:
        corner = home_plate(way["points"])[0]
        return (0.66, 0.50, 0.33) if math.dist(p, corner) < 32.0 else (0.22, 0.44, 0.24)
    if way["sport"] == "baseball":
        return (0.68, 0.53, 0.36)
    return (0.52, 0.50, 0.46)


def color(x, y, z):
    found = ground_color((x, y))
    if found:
        return found
    patch = maps.fractal(x / 30.0, y / 30.0, 3, 41) * 0.5 + 0.5
    wild = Vector((0.55, 0.45, 0.30)).lerp(Vector((0.42, 0.40, 0.22)), patch)
    lawn = Vector((0.40, 0.45, 0.22)).lerp(Vector((0.58, 0.48, 0.32)), patch)
    return tuple(lawn if inside((x, y), OUTLINE) else wild)


WALL = material("wall plaster", (0.86, 0.78, 0.62))
BRICK = material("wall brick", (0.62, 0.32, 0.22))
TRIM = material("trim paint", (0.45, 0.10, 0.14))
ROOF = material("roof corrugated", (0.45, 0.50, 0.55))
CONCRETE = material("stand concrete", (0.66, 0.66, 0.62))
SEAT = material("seat white paint", (0.93, 0.93, 0.92))
METAL = material("post metal", (0.90, 0.90, 0.88))
FENCE = material("fence metal", (0.20, 0.30, 0.26))
COURT = material("court paint", (0.62, 0.30, 0.22))
LINE = material("line paint", (0.95, 0.95, 0.90))
BLUE_COURT = material("volley court paint", (0.16, 0.36, 0.66))
WHITE = material("white plaster", (0.93, 0.93, 0.91))
TURF = material("turf paint", (0.22, 0.48, 0.30))
SCREEN = material("windscreen paint", (0.10, 0.42, 0.26))
YELLOW = material("post paint", (0.95, 0.80, 0.10))


def frame(rect):
    return Frame(rect.center, rect.angle, height(*rect.center))


def along_street(distance):
    for a, b in edges(STREET_AT):
        length = math.dist(a, b)
        if distance <= length:
            d = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
            return (a[0] + d[0] * distance, a[1] + d[1] * distance), d
        distance -= length
    return None


def entrance_frame():
    point, way_in = STREET_AT[1], Vector(STREET_AT[2]) - Vector(STREET_AT[1])
    way_in.normalize()
    return Frame(point, math.atan2(-way_in.x, way_in.y), height(*point))


def street_side():
    total = sum(math.dist(a, b) for a, b in edges(STREET_AT))
    distance, count = 20.0, 0
    while distance < total - 6.0:
        point, d = along_street(distance)
        sign = 1 if count % 2 else -1
        spot = (point[0] - d[1] * sign * 7.2, point[1] + d[0] * sign * 7.2)
        in_front_of_sign = math.dist(spot, GYM.at(0, GYM.size[1] / 2 + 10.0)) < 24.0
        prop("lamp_post" if count % 3 == 0 or in_front_of_sign else "oak", spot, 0, 1.5)
        distance, count = distance + 13.0, count + 1


def prop(name, spot, turn=0.0, room=2.0):
    x, y = spot
    if not clear(x, y, room) or line_distance(spot, STREET_AT) < STREET_WIDTH / 2 + 1.5:
        return
    maps.prop(name, x, y, turn=turn)
    block(spot, (2.4, 2.4))


def court_lines(court, u):
    for du, dv, size in ((0, -7.5, (28.0, 0.18)), (0, 7.5, (28.0, 0.18)), (-14, 0, (0.18, 15.0)),
                         (14, 0, (0.18, 15.0)), (0, 0, (0.18, 15.0)), (-8.2, 0, (0.18, 4.9)), (8.2, 0, (0.18, 4.9)),
                         (-11.1, -2.45, (5.8, 0.18)), (-11.1, 2.45, (5.8, 0.18)), (11.1, -2.45, (5.8, 0.18)), (11.1, 2.45, (5.8, 0.18))):
        court.box(u + du, dv, size, 0.0, 0.09, LINE, False)


def hoop(court, u, sign):
    court.box(u + sign * 14.6, 0, (0.3, 0.3), 0.0, 3.4, METAL)
    court.box(u + sign * 13.9, 0, (0.15, 1.9), 2.9, 4.0, LINE)
    court.box(u + sign * 13.5, 0, (0.6, 0.6), 3.0, 3.1, TRIM, False)


def volleyball(rect):
    court = Frame(rect.center, math.radians(62.0), height(*rect.center))
    court.slab(0, 0, (31.0, 30.0), 0.08, COURT)
    for v in (-7.0, 7.0):
        court.slab(0, v, (18.0, 9.0), 0.12, BLUE_COURT)
        for du, dv, size in ((0, -4.5, (18.0, 0.15)), (0, 4.5, (18.0, 0.15)), (-9.0, 0, (0.15, 9.0)),
                             (9.0, 0, (0.15, 9.0)), (-3.0, 0, (0.15, 9.0)), (3.0, 0, (0.15, 9.0))):
            court.box(du, v + dv, size, 0.0, 0.14, LINE, False)
        for side in (-5.0, 5.0):
            court.box(0, v + side, (0.2, 0.2), 0.0, 2.5, METAL)
        for z in (1.5, 1.85, 2.2, 2.4):
            court.box(0, v, (0.04, 10.0), z, z + 0.05, LINE, False)
    for u in (-15.5, 15.5):
        court.box(u, 0, (0.2, 30.0), -0.5, 2.6, SCREEN)


def outdoor_courts():
    volleyball(COURTS[0])
    volleyball(COURTS[2])


def parked_cars():
    lot = Frame(LOT.center, LOT.angle, height(*LOT.center))
    for u in range(-27, 28, 6):
        for v in (-11.0, 11.0):
            if rng.random() < 0.6:
                prop("car", lot.at(u, v), 90 * round(math.degrees(LOT.angle + math.pi / 2) / 90), 1.0)


def stadium():
    way = BY_ID[477968353]
    corner, first, second = home_plate(way["points"])
    back = -(first + second).normalized()
    middle = math.atan2(back.y, back.x)
    floor = height(*corner)
    for part in range(-7, 8):
        angle = middle + math.radians(part * 10.0)
        for row in range(6):
            radius = 13.0 + row * 1.1
            spot = (corner.x + math.cos(angle) * radius, corner.y + math.sin(angle) * radius)
            box(spot, (1.15, radius * 0.19), angle, floor - 1.0, floor + 0.45 * (row + 1), CONCRETE)
        outer = (corner.x + math.cos(angle) * 19.0, corner.y + math.sin(angle) * 19.0)
        box(outer, (6.0, 3.7), angle, floor + 6.0, floor + 6.3, METAL, False)
        if part % 2:
            far = (corner.x + math.cos(angle) * 20.5, corner.y + math.sin(angle) * 20.5)
            box(far, (0.4, 0.4), angle, floor - 0.5, floor + 6.0, METAL)


def gridiron():
    rect = Rect(BY_ID[477968356]["points"])
    field = Frame(rect.center, rect.angle, height(*rect.center))
    half = rect.size[0] / 2 - 6.0
    for k in range(-5, 6):
        field.box(k * half / 6.0, 0, (0.2, rect.size[1] - 14.0), -0.4, 0.06, LINE, False)
    for sign in (-1, 1):
        u = sign * half
        field.box(u, 0, (0.35, 0.35), -0.5, 3.0, YELLOW)
        field.box(u, 0, (0.25, 5.9), 3.0, 3.25, YELLOW, False)
        for v in (-2.8, 2.8):
            field.box(u, v, (0.2, 0.2), 3.25, 9.0, YELLOW, False)


def grandstand():
    track = frame(TRACK_RECT)
    front = -(TRACK_RECT.size[1] / 2 + 7.0)
    for u in (-27.0, 0.0, 27.0):
        track.steps(u, front, 8, 24.0, CONCRETE, (0, -1))
        for row in (2, 4, 6):
            track.box(u, front - row * 0.9, (22.0, 0.3), 0.45 * (row + 1), 0.45 * (row + 1) + 0.12, SEAT, False)
        for post in (-11.0, 11.0):
            track.box(u + post, front - 7.4, (0.4, 0.4), 0.0, 8.0, METAL)
    track.box(0, front - 5.0, (80.0, 7.0), 8.0, 8.3, ROOF, False)
    for u in (-13.5, 13.5):
        track.wall((u - 1.4, front - 9.0), (u + 1.4, front - 9.0), 3.6, BRICK)
    for sign in (-1, 1):
        track.stairs(sign * 43.5, front, 3.6, 3.0, CONCRETE, (0, -1))
        track.box(sign * 41.0, front - 6.6, (3.0, 1.8), 3.3, 3.6, CONCRETE)


def lanes():
    points = TRACK["points"]
    for a, b in edges(points):
        length = math.dist(a, b)
        angle = math.atan2(b[1] - a[1], b[0] - a[0])
        for offset in (-3.6, -1.2, 1.2, 3.6):
            middle = ((a[0] + b[0]) / 2 - math.sin(angle) * offset, (a[1] + b[1]) / 2 + math.cos(angle) * offset)
            floor = height(*middle)
            box(middle, (length + 0.1, 0.15), angle, floor - 0.4, floor + 0.06, LINE, False)


def goals():
    for way in of("leisure", "pitch", "soccer") + [BY_ID[TURF_PITCH]]:
        if way["id"] == GRIDIRON or not all(in_ground(p) for p in way["points"]):
            continue
        rect = Rect(way["points"])
        goal = Frame(rect.center, rect.angle, height(*rect.center))
        for end in (-1, 1):
            u = end * (rect.size[0] / 2 - 2.0)
            for v in (-min(3.66, rect.size[1] / 8), min(3.66, rect.size[1] / 8)):
                goal.box(u, v, (0.25, 0.25), -0.5, 2.44, METAL)
            goal.box(u, 0, (0.25, min(3.66, rect.size[1] / 8) * 2 + 0.25), 2.44, 2.69, METAL)


def home_plate(points):
    ring_ = points[:-1]
    best = None
    for k, corner in enumerate(ring_):
        a, b = Vector(ring_[k - 1]) - Vector(corner), Vector(ring_[(k + 1) % len(ring_)]) - Vector(corner)
        score = (60 < math.degrees(a.angle(b)) < 120, a.length + b.length)
        if best is None or score > best[0]:
            best = (score, Vector(corner), a.normalized(), b.normalized())
    return best[1:]


def far_box(center, size, angle, low, top, paint):
    if max(abs(center[0]), abs(center[1])) < SIDE / 2 - 5:
        ground = height(*center)
        box(center, size, angle, ground + low, ground + top, paint)


def panels(a, b, tall, paint):
    count = max(1, round(math.dist(a, b) / 6.0))
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    for k in range(count):
        t = (k + 0.5) / count
        middle = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        far_box(middle, (math.dist(a, b) / count, 0.3), angle, -0.8, tall, paint)


def backstop(corner, first, second):
    back = -(first + second).normalized()
    side = Vector((-back.y, back.x))
    middle = corner + back * 7.0
    wings = [middle + side * sign * 5.0 for sign in (-1, 1)]
    panels(wings[0], wings[1], 5.0, FENCE)
    for wing, sign in zip(wings, (-1, 1)):
        panels(wing, wing + side * sign * 4.0 - back * 4.0, 3.5, FENCE)


def foul_line(corner, along, other, reach):
    far_box(corner + along * 27.0, (0.9, 0.9), math.atan2(along.y, along.x), -0.3, 0.15, LINE)
    far_box(corner + along * reach, (0.4, 0.4), 0.0, -0.5, 9.0, TRIM)
    out = -(other - along * other.dot(along)).normalized()
    angle = math.atan2(along.y, along.x)
    bench = corner + along * 20.0 + out * 8.0
    far_box(bench + out * 1.5, (12.0, 0.4), angle, -0.5, 1.4, BRICK)
    far_box(bench + out * 0.7, (10.0, 0.5), angle, -0.5, 0.45, ROOF)


def diamonds():
    for way in of("leisure", "pitch", "baseball"):
        corner, first, second = home_plate(way["points"])
        reach = Rect(way["points"]).size[0] * 0.7
        backstop(corner, first, second)
        foul_line(corner, first, second, reach)
        foul_line(corner, second, first, reach)
        for a, b in edges(way["points"]):
            if (Vector(a) - corner).length > reach * 0.6 and (Vector(b) - corner).length > reach * 0.6:
                panels(a, b, 2.4, FENCE)
        diamond = nogales_fields.Diamond(corner, first, second, height)
        build = nogales_fields.main_field if way["id"] == MAIN_FIELD else nogales_fields.dirt_field
        build(diamond, reach)


def freeway():
    foot = local([(69.0, 227.0)])[0]
    angle = math.atan2(nogales_freeway.ALONG[1], nogales_freeway.ALONG[0])
    nogales_freeway.build(Frame(foot, angle, height(*STREET_AT[1])))


def freeway_distance(p):
    foot = local([(69.0, 227.0)])[0]
    along = nogales_freeway.ALONG
    return abs((p[0] - foot[0]) * -along[1] + (p[1] - foot[1]) * along[0])


ARENA_AT = (-4, -160)


def fence_run(a, b):
    length = math.dist(a, b)
    angle = math.atan2(b[1] - a[1], b[0] - a[0])
    count = max(1, round(length / 6.0))
    for k in range(count):
        t = (k + 0.5) / count
        middle = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        if k % 6 == 5 or max(abs(middle[0]), abs(middle[1])) > SIDE / 2 - 3 or line_distance(middle, STREET_AT) < 12.0 or math.dist(middle, local([ARENA_AT])[0]) < 18.0:
            continue
        ground = height(*middle)
        box(middle, (length / count, 0.3), angle, ground - 0.8, ground + 2.2, FENCE)


def neighbours():
    for way in (w for w in WAYS if w["kind"] == "building"):
        rect = Rect(way["points"])
        x, y = rect.center
        clear_of_street = min(line_distance(p, STREET_AT) for p in way["points"]) > 14.0
        if max(abs(x), abs(y)) < SIDE / 2 - 8 and not inside(rect.center, OUTLINE) and clear_of_street and freeway_distance(rect.center) > 34.0:
            floor = min(height(*p) for p in way["points"])
            box(rect.center, rect.size, rect.angle, floor - 1.0, floor + 5.0, rng.choice((WALL, BRICK)))


def open_ground(p):
    if line_distance(p, TRACK["points"]) < 20.0:
        return False
    buildings = [corners(r, 4.0) for r in (GYM, CENTRE, POOL)]
    if any(inside(p, points) for points in buildings + [w["points"] for w in PITCHES]):
        return False
    return all(line_distance(p, w["points"]) > 5.0 for w in WAYS if w["kind"] == "highway")


def trees():
    for _ in range(1500):
        p = (rng.uniform(-SIDE / 2 + 4, SIDE / 2 - 4), rng.uniform(-SIDE / 2 + 4, SIDE / 2 - 4))
        wood = any(inside(p, w["points"]) for w in of("natural", "wood"))
        if (wood or rng.random() < (0.18 if inside(p, OUTLINE) else 0.06)) and open_ground(p):
            prop(rng.choice(("oak", "pine", "pine_small", "bush")), p, rng.uniform(0, 360), 3.0)


def open_for_cover(p):
    if not inside(p, OUTLINE) or line_distance(p, STREET_AT) < STREET_WIDTH / 2 + 2.0:
        return False
    if any(inside(p, corners(r, 3.0)) for r in (GYM, CENTRE, POOL)):
        return False
    if inside(p, zone(PLAZA_AT, PLAZA_SIZE, 4.0)) or inside(p, zone(PLAY_AT, PLAY_SIZE, 0.0)):
        return False
    if any(math.dist(p, spot) < 8.0 for _, spot in flag_places()):
        return False
    return math.dist(p, local([HELI])[0]) > 16.0 and freeway_distance(p) > 14.0


def war_zone():
    spot = local([HELI])[0]
    war.helicopter(spot, height(*spot), math.radians(35.0))
    for crater in local(CRATERS):
        war.crater_dirt(crater, height)
    total = sum(math.dist(a, b) for a, b in edges(STREET_AT))
    for count, distance in enumerate((48.0, 95.0, 150.0, 205.0, 262.0)):
        if distance < total - 8.0:
            point, direction = along_street(distance)
            war.barricade(point, direction, height(*point), 1 if count % 2 else -1)
            side = (-direction[1], direction[0])
            wreck = (point[0] + side[0] * 2.4 + direction[0] * 14.0, point[1] + side[1] * 2.4 + direction[1] * 14.0)
            war.burnt_car(wreck, height(*wreck), math.atan2(direction[1], direction[0]) + 0.3)
    lot = Frame(LOT.center, LOT.angle, height(*LOT.center))
    war.food_truck(lot.at(16.0, 6.0), lot.floor, LOT.angle)
    for u, v, turn in ((-22.0, -7.0, 0.4), (-8.0, 8.0, 1.9), (6.0, -9.0, 0.9), (24.0, -6.0, 2.6)):
        war.burnt_car(lot.at(u, v), lot.floor, LOT.angle + turn)
    for spot in local([(-12, -118), (-70, -110), (-95, -55), (40, 25), (30, 130), (-170, 90)]):
        war.fire(spot, height(*spot), 0.8)
        war.burnt_car(spot, height(*spot), spot[0] * 0.1)
    bounds = (-PLAY_X + 4, -PLAY_Y + 4, PLAY_X - 4, PLAY_Y - 4)
    print("Exported cover pieces:", war.scatter(bounds, height, open_for_cover))
    cover_gaps()


def cover_gaps():
    samples = [(x, y) for x in range(int(-PLAY_X) + 4, int(PLAY_X) - 4, 5) for y in range(int(-PLAY_Y) + 4, int(PLAY_Y) - 4, 5)]
    samples = [p for p in samples if inside(p, OUTLINE)]
    far = sum(1 for p in samples if clear(p[0], p[1], 9.0))
    print(f"Exported open ground farther than 9 m from cover: {100 * far / len(samples):.1f}%")


PLAZA_AT, PLAZA_SIZE = (-111, 116), (36.0, 40.0)
PLAY_AT, PLAY_SIZE = (-79, 182), (52.0, 56.0)


def zone(at, size, margin=2.0):
    center = local([at])[0]
    u, v = size[0] / 2 + margin, size[1] / 2 + margin
    ring_ = [turned(a, b, math.radians(-28.0)) for a, b in ((-u, -v), (u, -v), (u, v), (-u, v), (-u, -v))]
    return [(center[0] + x, center[1] + y) for x, y in ring_]


def off_the_drive(p):
    return line_distance(p, STREET_AT) > STREET_WIDTH / 2 + 2.0


RAVINE = [(38, 8), (68, -14), (104, -30), (158, -48)]


def placed(spot, degrees):
    here = local([spot])[0]
    return Frame(here, math.radians(degrees), height(*here))


def footprints():
    extra.restroom(placed((-93, 147), 62))
    extra.red_roof(placed((-82, 131), 62))
    extra.coffee(placed((-113, 141), -28))
    extra.bleacher_block(placed((-60, 262), 45))
    extra.warehouse(placed((146, 34), -28), (26.0, 20.0), "DULCERIA CANANEA")
    extra.warehouse(placed((58, 182), -28), (18.0, 12.0), "OOMAPAS")
    extra.stand(placed((-233, -78), 205), 18.0, material("grandstand plaster", (0.90, 0.52, 0.16)))
    corner, first, second = home_plate(BY_ID[MAIN_FIELD]["points"])
    for along, other in ((first, second), (second, first)):
        out = -(other - along * other.dot(along)).normalized()
        here = corner + along * 34.0 + out * 8.0
        angle = math.atan2(-out.x, out.y)
        extra.stand(Frame((here.x, here.y), angle, height(here.x, here.y)), 26.0, WHITE)


def dig_ravine(mesh):
    line = local(RAVINE)
    for vertex in mesh.vertices:
        away = line_distance((vertex.co.x, vertex.co.y), line)
        if away < 12.0:
            vertex.co.z -= 5.0 * (1.0 - maps.smoothstep(3.0, 11.0, away))


def in_ground(spot, margin=4.0):
    return max(abs(spot[0]), abs(spot[1])) < SIDE / 2 - margin


def open_land(spot):
    if not in_ground(spot):
        return False
    if any(line_distance(spot, w["points"]) < 7.0 for w in WAYS if w["kind"] == "highway"):
        return False
    if any(inside(spot, w["points"]) for w in PITCHES):
        return False
    return freeway_distance(spot) > 26.0 and line_distance(spot, STREET_AT) > 9.0


def wild(spot):
    return open_land(spot) and not inside(spot, OUTLINE)


def park_edge(spot):
    zones = (zone(PLAZA_AT, PLAZA_SIZE, 1.0), zone(PLAY_AT, PLAY_SIZE, -6.0))
    return open_land(spot) and not any(inside(spot, z) for z in zones) and all(math.dist(spot, at) > 7.0 for _, at in flag_places())


def forest():
    edge = SIDE / 2 - 5
    print("Exported hill plants:", extra.hills((-edge, -edge, edge, edge), wild, height, 650))
    for away in (-11.0, 11.0):
        extra.line_of_trees(STREET_AT[2:], away, "birch", 9.0, park_edge, height)
    for way in PITCHES:
        extra.line_of_trees(way["points"], -5.0, "birch", 17.0, park_edge, height)
        extra.line_of_trees(way["points"], 5.0, "oak", 21.0, park_edge, height)
    for away in (-12.0, 12.0):
        extra.line_of_trees(local(RAVINE), away, "oak", 5.0, open_land, height, (0.9, 1.5))
    extra.line_of_trees(OUTLINE, 3.5, "birch", 13.0, park_edge, height)
    extra.line_of_trees(STREET_AT[5:], 13.0, "palm", 16.0, park_edge, height)


def real_sites():
    plaza = local([PLAZA_AT])[0]
    sites.plaza(Frame(plaza, math.radians(-28.0), height(*plaza)), PLAZA_SIZE)
    play = local([PLAY_AT])[0]
    ground = Frame(play, math.radians(-28.0), height(*play))
    sites.playground(ground)
    extra.terraces(ground)
    sites.offices(lambda spot: local([spot])[0], height)
    footprints()
    for spot, build in ((ARENA_AT, sites.arena), ((56, 30), sites.fountain)):
        here = local([spot])[0]
        build(here, height(*here))


def groves():
    for area, count in (((-40, 90, 30, 185), 45), ((0, -20, 60, 70), 25), ((-95, -150, -40, -112), 22),
                        ((10, -110, 40, -40), 14), ((-240, 60, -170, 110), 14), ((20, 130, 75, 185), 10)):
        x0, y0 = local([area[:2]])[0]
        x1, y1 = local([area[2:]])[0]
        sites.grove((x0, y0, x1, y1), count, off_the_drive, height)


def landmarks():
    hall, dome = frame(GYM), frame(CENTRE)
    places.mural(hall, GYM.size[1] / 2 + 0.34, -36.0, 36.0, 0.3, 4.2, ((-8.5, 2.2), (9.0, 2.2), (32.0, 2.2)))
    places.mural(dome, -CENTRE.size[1] / 2 - 0.34, -21.0, 21.0, 0.2, 3.1, ((0.0, 3.0), (-12.0, 1.8), (12.0, 1.8)))
    places.braces(dome, -CENTRE.size[1] / 2 - 2.2, -21.0, -5.0, 5.0)
    places.braces(dome, -CENTRE.size[1] / 2 - 2.2, 6.0, 20.0, 5.0)
    for spot, turn, build in (((-150, -22), 152, places.kiosk), ((-94, 0), 62, places.office), ((122, 62), 62, places.unfinished)):
        at = local([spot])[0]
        build(places.frame_at(at, turn, height))
    track = frame(TRACK_RECT)
    places.grandstand_wall(track, -(TRACK_RECT.size[1] / 2 + 7.0) - 7.3)
    pitch = Rect(BY_ID[TURF_PITCH]["points"])
    places.fast_pitch(frame(pitch), pitch.size)
    real_sites()
    places.drive_edges(STREET_AT, height, STREET_WIDTH / 2 + 0.4)
    for u in (-30.0, -14.0, 2.0, 18.0):
        for v in (-16.0, 16.0):
            spot = Frame(LOT.center, LOT.angle, 0.0).at(u, v)
            if clear(*spot, 0.8):
                places.palm(spot, height(*spot))
    bin_spot = local([(-118, 56)])[0]
    places.bin_and_lamp(bin_spot, height(*bin_spot))
    for u in (-70.0, 70.0):
        for v in (-52.0, 52.0):
            spot = TRACK_RECT.at(u, v)
            places.light_tower(spot, height(*spot))
    corner, first, second = home_plate(BY_ID[MAIN_FIELD]["points"])
    places.stadium_back(corner, first, second, height(*corner))


def ziplines():
    track = frame(TRACK_RECT)
    stand = -(TRACK_RECT.size[1] / 2 + 7.0) - 8.5
    lot = Frame(LOT.center, LOT.angle, 0.0)
    pairs = ((track.at(-30.0, stand), track.at(-52.0, 8.0)), (lot.at(-30.0, 17.0), lot.at(26.0, -17.0)))
    for number, ends in enumerate(pairs, start=1):
        for suffix, (x, y) in zip(("", " to"), ends):
            tall = 9.0 if number == 1 and not suffix else 5.0
            empty(f"zipline {number}{suffix}", "SINGLE_ARROW", x, y, size=tall)["height"] = tall


def side_roads():
    skip = {544233654, 1095196932}
    for way in (w for w in WAYS if w["kind"] == "highway" and w["type"] in ROADS and w["id"] not in skip):
        points = [p for p in way["points"] if max(abs(p[0]), abs(p[1])) < SIDE / 2 - 4]
        if len(points) > 1:
            yield (points, *ROADS[way["type"]])


def paths():
    drawn = [(STREET_AT, STREET_WIDTH, True), *side_roads()]
    for points, width, _ in drawn[1:] + drawn[:1]:
        maps.flatten_under(bpy.data.objects["terrain"], points, width, ease=3.0)
    for points, width, paved in drawn:
        maps.road(points, width, paved)


def level_freeway(mesh):
    floor = height(*STREET_AT[1])
    for vertex in mesh.vertices:
        weight = 1.0 - maps.smoothstep(25.0, 38.0, freeway_distance((vertex.co.x, vertex.co.y)))
        vertex.co.z += (floor - vertex.co.z) * weight


CRATERS = [(-58, -44), (-30, 2), (-22, -40), (60, 70), (105, 112), (-205, -150), (-150, -120), (95, -110), (-6, 40), (-228, -88)]
HELI = (-43.0, -20.0)


def dig_craters(mesh):
    spots = local(CRATERS)
    for vertex in mesh.vertices:
        for x, y in spots:
            reach = math.hypot(vertex.co.x - x, vertex.co.y - y)
            if reach < 7.0:
                vertex.co.z += -1.5 * (1.0 - maps.smoothstep(1.0, 4.0, reach)) + 0.45 * max(0.0, 1.0 - abs(reach - 4.8) / 1.6)


def level_floors():
    mesh = bpy.data.objects["terrain"].data
    for rect in (GYM, CENTRE, POOL):
        area, floor = corners(rect, 2.0), height(*rect.center)
        for vertex in mesh.vertices:
            if inside((vertex.co.x, vertex.co.y), area):
                vertex.co.z = floor
    level_freeway(mesh)
    dig_craters(mesh)
    dig_ravine(mesh)
    mesh.update()


def empty(name, kind, x, y, size=1.0, turn=0.0, lift=0.0, scale=(1, 1, 1), z=None):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = kind
    obj.empty_display_size = size
    obj.location = (x, y, (maps.ground_at(x, y) or 0.0) + lift if z is None else z)
    obj.rotation_euler = (0, 0, math.radians(turn))
    obj.scale = scale
    bpy.context.scene.collection.objects.link(obj)
    return obj


def facing(x, y, to_x, to_y):
    return math.degrees(math.atan2(to_y - y, to_x - x)) - 90.0


def ring(center, inner, outer, count):
    for k in range(64):
        radius = inner + (outer - inner) * (k // 16) / 3
        x, y = center[0] + math.cos(math.tau * k / 16) * radius, center[1] + math.sin(math.tau * k / 16) * radius
        if clear(x, y) and abs(x) < PLAY_X - 2 and abs(y) < PLAY_Y - 2:
            yield x, y
            count -= 1
        if count == 0:
            return


def flag_places():
    start = math.dist(STREET_AT[0], STREET_AT[1])
    return (("A", along_street(start + 55.0)[0]), ("B", along_street(start + 140.0)[0]), ("C", GYM.at(0, 0)),
            ("D", LOT.center), ("E", local([(-150, -48)])[0]))


def flags():
    for name, (x, y) in flag_places():
        flag = empty(f"flag {name}", "CIRCLE", x, y, size=9.0, z=height(x, y) + 0.2)
        flag.rotation_euler = (math.pi / 2, 0, 0)
        found = list(ring((x, y), 5.0, 14.0, 8))
        assert len(found) >= 6, f"flag {name} has room for {len(found)} spawns"
        for sx, sy in found:
            empty(f"spawn {name}", "ARROWS", sx, sy, turn=facing(sx, sy, x, y), z=height(sx, sy) + 0.2)


def bases():
    entrance = along_street(math.dist(STREET_AT[0], STREET_AT[1]) + 12.0)[0]
    corner, first, second = home_plate(BY_ID[MAIN_FIELD]["points"])
    middle = corner + (first + second).normalized() * 30.0
    far = (middle.x, middle.y)
    for team, center in (("blue", entrance), ("red", far)):
        found = list(ring(center, 3.0, 16.0, 12))
        assert len(found) >= 8, f"{team} base has room for {len(found)} spawns"
        for x, y in found:
            empty(f"spawn {team}", "ARROWS", x, y, turn=facing(x, y, *GYM.center))


def day():
    scene = bpy.context.scene
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 4.0
    sun.data.color = (1.0, 0.92, 0.80)
    sun.rotation_euler = Vector((0, 0, 1)).rotation_difference(Vector((-0.45, -0.40, 0.70)).normalized()).to_euler()
    scene.collection.objects.link(sun)
    scene.world = scene.world or bpy.data.worlds.new("World")
    scene.world.color = (0.45, 0.62, 0.84)
    scene.shitshooter_fog_start = 420.0
    scene.shitshooter_fog_end = 1100.0


def off_ground(obj):
    edge = SIDE / 2
    if obj.type == "CURVE":
        points = [obj.matrix_world @ point.co.to_3d() for spline in obj.data.splines for point in spline.points]
    elif obj.data.library is not None:
        points = [obj.matrix_world.translation]
    else:
        points = [obj.matrix_world @ vertex.co for vertex in obj.data.vertices]
    if any(max(abs(p.x), abs(p.y)) > edge + 0.01 for p in points):
        return True
    return obj.type == "MESH" and obj.data.library is not None and maps.ground_at(points[0].x, points[0].y) is None


def check_bounds():
    bpy.context.view_layer.update()
    scene = [o for o in bpy.context.scene.objects if o.type in ("MESH", "CURVE") and o.name != "terrain"]
    bad = [o for o in scene if off_ground(o)]
    print(f"Exported bounds check: {len(scene)} objects, {len(bad)} off the ground")
    for obj in bad[:12]:
        where = obj.matrix_world.translation if obj.type == "MESH" and obj.data.library else None
        print("Exported off ground:", obj.name, obj.data.name, where)
    assert not bad, f"{len(bad)} objects stand outside the ground"


def hide_user_folder(path):
    with open(path, "rb") as source:
        data = zstandard.ZstdDecompressor().stream_reader(source, read_across_frames=True).read()
    home = os.path.expanduser("~")
    user = os.path.basename(home)
    data = data.replace(home.encode(), (home[: -len(user)] + "_" * len(user)).encode())
    with open(path, "wb") as target:
        target.write(zstandard.ZstdCompressor(level=19).compress(data))


def save():
    check_bounds()
    blend = os.path.join(ROOT, "blender", "nogales.blend")
    maps.remember_placements(bpy.context.scene)
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.file.make_paths_relative()
    ok, lines = maps.export(bpy.context, os.path.join(ROOT, "assets", "maps", f"{NAME}.json"))
    print("\n".join(line for line in lines if "tube(s)" not in line))
    bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
    hide_user_folder(blend)
    if not ok:
        sys.exit(1)


def rooms():
    nogales_rooms.build({name: (frame(rect), rect.size) for name, rect in (("gym", GYM), ("centre", CENTRE), ("pool", POOL))})


def main():
    maps.register()
    for obj in list(bpy.context.scene.objects):
        bpy.data.objects.remove(obj)
    maps.terrain_mesh(SIDE, height, color)
    paths()
    level_floors()
    freeway()
    nogales_entrance.build(entrance_frame())
    rooms()
    outdoor_courts()
    grandstand()
    lanes()
    goals()
    diamonds()
    stadium()
    gridiron()
    parked_cars()
    for a, b in edges(OUTLINE):
        fence_run(a, b)
    neighbours()
    landmarks()
    groves()
    war_zone()
    street_side()
    trees()
    forest()
    bpy.context.view_layer.update()
    flags()
    bases()
    ziplines()
    empty("hill", "SPHERE", *GYM.center, size=4.0)
    for name, (x, y) in flag_places()[1:4]:
        empty("armor", "PLAIN_AXES", x + 3.0, y + 3.0, size=0.5)
    empty("play", "CUBE", 0.0, 0.0, lift=10.0, scale=(PLAY_X, PLAY_Y, 20.0))
    day()
    save()


main()
