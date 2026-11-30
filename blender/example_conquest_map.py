"""Builds a small conquest map with the ShitShooter map tools, to start from
and to show everything a map file can hold: rolling ground with a knoll in
the middle, a paved road from one base to the other and a dirt track across
it, a farm, a ruin and a depot dressed with the game's own models, three
flags with the spawns round each, a base for each team, a hill, jump pads,
ziplines and armor.

It is the same turned half way round, so neither team has the better side.

Saves blender/example_conquest.blend and exports "blender/example
conquest.json" (copy it into your maps folder to play it).

Run with:
blender --background --factory-startup --python blender/example_conquest_map.py -- <repo root>
"""
import contextlib
import math
import os
import random
import sys

import bpy
from mathutils import Vector

ROOT = sys.argv[sys.argv.index("--") + 1]
sys.path.insert(0, os.path.join(ROOT, "blender"))
import shitshooter_maps as maps  # noqa: E402

maps.register()
scene = bpy.context.scene
for obj in list(scene.objects):
    bpy.data.objects.remove(obj)

# ---------------------------------------------------------------- to tune by playing

# The ground is this wide, and this much of it is played in (from the middle).
SIDE = 168.0
PLAY = 68.0
# The flags (name, x, y), and how far from one still takes it.
FLAGS = (("A", -42.0, -6.0), ("B", 0.0, 0.0), ("C", 42.0, 6.0))
REACH = 9.0
# Each base is this far from the middle; blue's is south (-Y), red's north.
BASE = 54.0
# The knoll in the middle: how high, and how far out its foot is.
KNOLL, KNOLL_FOOT = 3.0, 26.0
# How much the ground rolls, in metres either way.
ROLL = 1.6
# The ziplines: one from each side flag up onto the knoll, the other its
# twin half a turn round. Where its two poles stand (x, y each), and how
# tall they are.
ZIPLINE = ((-33.0, -13.0), (-7.0, -9.0))
ZIP_POLES = 4.5

rng = random.Random(7)


@contextlib.contextmanager
def own_dice(seed):
    """What is made inside this draws from dice of its own, so that adding
    something to the map leaves everything made after it as it was."""
    global rng
    kept, rng = rng, random.Random(seed)
    try:
        yield
    finally:
        rng = kept


def group(name):
    made = bpy.data.collections.new(name)
    scene.collection.children.link(made)
    return made


GROUND, BUILT, WILD, MARKERS = group("ground"), group("built"), group("wild"), group("markers")


def both(x, y, turn=0.0):
    """A place and its twin half a turn round the middle."""
    return ((x, y, turn), (-x, -y, turn + 180.0))


# ---------------------------------------------------------------- the ground

# Level ground (x, y, how far out), for what is built to stand on.
SITES = [(x, y, 13.0) for _, x, y in FLAGS] + [(0.0, -BASE, 15.0), (0.0, BASE, 15.0)]


def rolling(x, y):
    h = maps.fractal(x / 42.0, y / 42.0, 3, 5) * ROLL
    # The knoll the middle flag stands on, its top level.
    reach = math.hypot(x, y)
    return h + KNOLL * (1.0 - maps.smoothstep(8.0, KNOLL_FOOT, reach))


def height(x, y):
    h = rolling(x, y)
    for sx, sy, out in SITES:
        weight = 1.0 - maps.smoothstep(out, out + 9.0, math.hypot(x - sx, y - sy))
        h += (rolling(sx, sy) - h) * weight
    return h


def color(x, y, z):
    grass, dark, dry = Vector((0.33, 0.42, 0.17)), Vector((0.20, 0.30, 0.11)), Vector((0.48, 0.45, 0.24))
    patch = maps.fractal(x / 28.0, y / 28.0, 3, 77) * 0.35 + maps.fractal(x / 7.0, y / 7.0, 2, 78) * 0.25 + 0.5
    c = dark.lerp(grass, min(max(patch, 0.0), 1.0))
    c = c.lerp(dry, maps.smoothstep(0.2, 0.6, maps.fractal(x / 70.0, y / 70.0, 2, 91)) * 0.7)
    # Trodden earth where the flags and the bases are.
    for sx, sy, out in SITES:
        c = c.lerp(Vector((0.47, 0.38, 0.26)), (1.0 - maps.smoothstep(out - 6.0, out, math.hypot(x - sx, y - sy))) * 0.45)
    return tuple(c)


terrain = maps.terrain_mesh(SIDE, height, color, collection=GROUND)

# The road from base to base, bending round the knoll, and a track across
# from the farm to the depot. The ground is levelled under both.
ROADS = (
    ([(-7, -SIDE / 2), (-7, -44), (-19, -20), (-22, 0), (-14, 22), (7, 44), (7, SIDE / 2)], 6.0, True),
    ([(-PLAY, -10), (-42, -15), (-24, -10), (0, -9), (20, -2), (42, 15), (PLAY, 10)], 3.5, False),
)
# The track first: where they cross, the road is the one left level.
for points, width, paved in reversed(ROADS):
    maps.flatten_under(terrain, points, width)
for points, width, paved in ROADS:
    maps.road(points, width, paved, collection=GROUND)


def clear_of_roads(x, y, margin):
    for points, width, _ in ROADS:
        for a, b in zip(points, points[1:]):
            a, b, p = Vector(a), Vector(b), Vector((x, y))
            t = min(max((p - a).dot(b - a) / (b - a).length_squared, 0.0), 1.0)
            if (p - a.lerp(b, t)).length < width / 2.0 + margin:
                return False
    return True


# ---------------------------------------------------------------- what is built


def stand(name, x, y, turn=0.0, sink=0.0, into=BUILT):
    obj = maps.prop(name, x, y, turn=turn, collection=into)
    obj.location.z -= sink
    return obj


def farm_and_depot():
    """The farm by flag A, and half a turn round it the depot by flag C:
    the same cover, in other clothes."""
    _, ax, ay = FLAGS[0]
    for (x, y, turn), kind in zip(both(ax - 14, ay + 12), ("house", "warehouse")):
        stand(kind, x, y, turn if kind == "house" else turn + 90)
    for (x, y, turn), kind in zip(both(ax + 6, ay - 24), ("barn", "house_tall_brick")):
        stand(kind, x, y, turn + 90)
    for (x, y, turn), kind in zip(both(ax - 6, ay + 4), ("haybale", "crates")):
        stand(kind, x, y, turn)
    for (x, y, turn), kind in zip(both(ax + 5, ay + 8), ("crates", "container")):
        stand(kind, x, y, turn + 90)
    for (x, y, turn), kind in zip(both(ax + 9, ay - 3), ("well", "barrels")):
        stand(kind, x, y, turn)
    for (x, y, turn), kind in zip(both(ax - 8, ay - 9), ("car", "car")):
        stand(kind, x, y, turn)
    for k in range(3):
        for x, y, turn in both(ax - 22 + 4 * k, ay - 2):
            stand("fence", x, y, turn)


def middle():
    """The knoll: a ruin beside the flag, and sandbags facing each base."""
    stand("ruin", 15.5, -1.0, 90)
    stand("rock_large", -5.5, 5.0, 40, sink=0.3, into=WILD)
    for x, y, turn in both(-3.0, -7.5) + both(3.0, -7.5) + both(-10.0, -12.0, 90):
        stand("sandbags", x, y, turn)
    for x, y, turn in both(13.0, -14.0):
        stand("tank_wreck", x, y, turn)


def bases():
    """Each team's: a bunker behind, a wall of bastions with two ways out in
    front, so nobody is shot where they come in."""
    for x, y, turn in both(0.0, -BASE - 9.5):
        stand("bunker", x, y, turn + 180)
    for x, y, turn in both(-12.0, -BASE + 9.0) + both(0.0, -BASE + 9.0) + both(12.0, -BASE + 9.0):
        stand("bastion", x, y, turn)
    for x, y, turn in both(-16.0, -BASE - 4.0, 90) + both(16.0, -BASE - 4.0, 90):
        stand("tent", x, y, turn)
    for x, y, turn in both(-20.0, -BASE + 16.0) + both(22.0, -BASE + 20.0):
        stand("crates", x, y, turn)


def woods():
    """Trees and rocks, wherever nothing is built and no road runs: thick
    beyond the part that is played in, a few inside it to break the long
    views between the bases and the flags."""
    built = [(o.location.x, o.location.y, max(o.dimensions.x, o.dimensions.y) / 2.0 + 2.0) for o in BUILT.objects]
    with own_dice(21):
        placed = []
        for _ in range(900):
            x, y = rng.uniform(-SIDE / 2 + 3, SIDE / 2 - 3), rng.uniform(-SIDE / 2 + 3, SIDE / 2 - 3)
            outside = max(abs(x), abs(y)) > PLAY + 1.5
            thick = maps.fractal(x / 30.0, y / 30.0, 3, 57)
            if rng.random() > (0.55 if outside else 0.16 if thick > 0.0 else 0.03):
                continue
            # Not where the walls nobody sees are, half in and half out.
            if abs(max(abs(x), abs(y)) - PLAY) < 1.5 or not clear_of_roads(x, y, 2.5):
                continue
            if any(math.hypot(x - sx, y - sy) < out - 2.0 for sx, sy, out in SITES):
                continue
            if any(math.hypot(x - bx, y - by) < room for bx, by, room in built) or any(math.hypot(x - px, y - py) < 3.5 for px, py in placed):
                continue
            placed.append((x, y))
            pick = rng.random()
            kind = "pine" if pick < 0.4 else "pine_small" if pick < 0.6 else "oak" if pick < 0.8 else "birch" if pick < 0.9 else "bush"
            obj = stand(kind, x, y, rng.uniform(0, 360), into=WILD)
            obj.scale = (rng.uniform(0.85, 1.25),) * 3
    with own_dice(22):
        for _ in range(26):
            x, y = rng.uniform(-PLAY + 4, PLAY - 4), rng.uniform(-PLAY + 4, PLAY - 4)
            if not clear_of_roads(x, y, 3.0) or any(math.hypot(x - sx, y - sy) < out for sx, sy, out in SITES):
                continue
            if any(math.hypot(x - bx, y - by) < room + 2.0 for bx, by, room in built):
                continue
            # A rock and its twin, sunk a little so no side floats.
            kind = rng.choice(("rock_medium", "rock_medium", "rock_flat", "rock_large"))
            for px, py, turn in both(x, y, rng.uniform(0, 360)):
                stand(kind, px, py, turn, sink=0.25, into=WILD)


farm_and_depot()
middle()
bases()
woods()

# ---------------------------------------------------------------- markers


def empty(name, kind, x, y, size=1.0, turn=0.0, lift=0.0, scale=(1, 1, 1)):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = kind
    obj.empty_display_size = size
    obj.location = (x, y, (maps.ground_at(x, y) or 0.0) + lift)
    obj.rotation_euler = (0, 0, math.radians(turn))
    obj.scale = scale
    MARKERS.objects.link(obj)
    return obj


# What stands where, seen from above (x0, y0, x1, y1): nobody comes in inside it.
bpy.context.view_layer.update()
FOOTPRINTS = []
for obj in list(BUILT.objects) + list(WILD.objects):
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    FOOTPRINTS.append((min(c.x for c in corners), min(c.y for c in corners), max(c.x for c in corners), max(c.y for c in corners)))


def clear(x, y, room=1.5):
    """Is (x, y) at least `room` from everything standing on the map?"""
    return all(math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1)) >= room for x0, y0, x1, y1 in FOOTPRINTS)


def facing(x, y, to_x, to_y):
    """The turn that faces an empty's Y axis from (x, y) towards a place."""
    return math.degrees(math.atan2(to_y - y, to_x - x)) - 90.0


for name, fx, fy in FLAGS:
    flag = empty(f"flag {name}", "CIRCLE", fx, fy, size=REACH)
    flag.rotation_euler = (math.pi / 2, 0, 0)
    # Its holders come in round it, a little way off, looking at it: eight
    # places of the sixteen round it with nothing standing in them.
    ring = [(fx + math.cos(math.tau * k / 16) * 11.5, fy + math.sin(math.tau * k / 16) * 11.5) for k in range(16)]
    free = [(x, y) for x, y in ring if clear(x, y)]
    assert len(free) >= 8, f"flag {name} has room for {len(free)} spawns round it"
    for x, y in free[::2][:8] if len(free[::2]) >= 8 else free[:8]:
        empty(f"spawn {name}", "ARROWS", x, y, turn=facing(x, y, fx, fy))

# The bases: two rows of eight behind the bastions, facing the middle.
for team, side in (("blue", -1.0), ("red", 1.0)):
    for row in range(2):
        for column in range(8):
            x, y = (column - 3.5) * 3.2 * side, side * (BASE + 1.5 + row * 2.6)
            assert clear(x, y, 1.0), f"something stands in the {team} base's spawn at {x}, {y}"
            empty(f"spawn {team}", "ARROWS", x, y, turn=facing(x, y, x, 0.0))

empty("hill", "SPHERE", FLAGS[1][1], FLAGS[1][2], size=4.0)

# A pad behind each base's wall that throws you half way to the knoll, and
# a plain one either side of the knoll: run over it and you clear the
# sandbags.
for number, (x, y, _) in enumerate(both(18.0, -BASE + 6.0), start=1):
    pad = empty(f"pad {number}", "CUBE", x, y, scale=(1.2, 1.2, 0.1))
    pad["over"] = 4.0
    empty(f"pad {number} to", "SINGLE_ARROW", x * 0.72, y * 0.45, size=2.0).rotation_euler = (math.pi, 0, 0)
for x, y, _ in both(-13.5, 5.0):
    empty("pad", "CUBE", x, y, scale=(1.0, 1.0, 0.1))["up"] = 5.0

# A zipline from each side flag up onto the knoll: an arrow as tall as the
# pole where each of its two poles stands.
for number, ((ax, ay, _), (bx, by, _)) in enumerate(zip(both(*ZIPLINE[0]), both(*ZIPLINE[1])), start=1):
    for name, x, y in ((f"zipline {number}", ax, ay), (f"zipline {number} to", bx, by)):
        assert clear(x, y, 1.0), f"something stands where {name}'s pole goes, at {x}, {y}"
        empty(name, "SINGLE_ARROW", x, y, size=ZIP_POLES)["height"] = ZIP_POLES

# Armor: by the middle flag, and on each side's way to its near flag.
for x, y in ((-2.5, 3.0), (2.5, -3.0), (-30.0, -30.0), (30.0, 30.0), (36.0, -22.0), (-36.0, 22.0)):
    empty("armor", "PLAIN_AXES", x, y, size=0.5)

# The part that is played in, walled in by walls nobody sees.
empty("play", "CUBE", 0.0, 0.0, lift=10.0, scale=(PLAY, PLAY, 20.0))

# ---------------------------------------------------------------- the day

# Late morning: the sun out of the south-east, so neither base looks into it.
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 4.0  # daylight
sun.data.color = (1.0, 0.94, 0.84)
sun.rotation_euler = Vector((0, 0, 1)).rotation_difference(Vector((0.62, -0.28, 0.73)).normalized()).to_euler()
sun.location = (60, -30, 60)
MARKERS.objects.link(sun)
if scene.world is None:
    scene.world = bpy.data.worlds.new("World")
scene.world.color = (0.47, 0.60, 0.80)
scene.shitshooter_fog_start = 90.0
scene.shitshooter_fog_end = 420.0

# Where the script put everything, for blender/placements.py to tell what
# was moved by hand since.
maps.remember_placements(scene)

path = os.path.join(ROOT, "blender", "example conquest.json")
blend = os.path.join(ROOT, "blender", "example_conquest.blend")
# Saved first, so the library's models are linked by a path from this file.
bpy.ops.wm.save_as_mainfile(filepath=blend)
bpy.ops.file.make_paths_relative()
ok, lines = maps.export(bpy.context, path)
print("\n".join(lines))
scene["shitshooter_path"] = bpy.path.relpath(path)
bpy.ops.wm.save_as_mainfile(filepath=blend)
if not ok:
    sys.exit(1)
