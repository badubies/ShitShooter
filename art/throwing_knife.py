"""Builds the throwing knife: an original one-piece steel knife, a
double-edged spear point ground to a diamond section, a bare ricasso, a
handle wrapped in dark cord between two steel bands, and a lanyard hole
through the bare pommel. Balanced for throwing, so it is all one bar of
steel, thin and flat.

Built for the game like the guns (see gunkit.py): metres, `size` (0.25 m)
long, the point along -Z in the file, centred. It has no sights; its
`MuzzlePoint` is at its middle, where the knife thrown leaves from (the
held knife is hidden as it goes, and the thrown one takes its place).

Saves art/throwing_knife.blend and exports
assets/models/weapons/throwing_knife.glb. Run with:
blender --background --factory-startup --python throwing_knife.py -- <repo root>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import Kit, Part, boolean, empty, rounded_polygon  # noqa: E402

ROOT = sys.argv[sys.argv.index("--") + 1]

# Laid out in true millimetres, the pommel at y = 0, the point at y = LENGTH,
# the flat of the blade across X.
LENGTH = 250.0
THICK = 4.0
HANDLE = 104.0
WRAP = (14.0, 92.0)

kit = Kit("ThrowingKnife", LENGTH, LENGTH)
STEEL = kit.material("Steel", (0.42, 0.44, 0.47), roughness=0.32)
EDGE = kit.material("Edge", (0.72, 0.74, 0.77), roughness=0.2)
CORD = kit.material("Cord", (0.035, 0.03, 0.03), roughness=0.85)
BAND = kit.material("Band", (0.16, 0.17, 0.18), roughness=0.45)

# The handle: a flat bar, a little waisted, its pommel rounded off.
part = Part()
part.prism("x", rounded_polygon([(0.0, -9.5), (0.0, 9.5), (HANDLE, 8.5), (HANDLE, -8.5)], 5.0, per_corner=4),
           -THICK / 2, THICK / 2, STEEL)

# The blade, from the ricasso to the point: a diamond section, its spine
# full thickness along the middle and both edges ground to nearly nothing.
def section(y, half, spine=THICK / 2):
    return [(0.0, y, half), (spine, y, half * 0.25), (spine, y, -half * 0.25), (0.0, y, -half),
            (-spine, y, -half * 0.25), (-spine, y, half * 0.25)]


stations = [(HANDLE - 0.5, 8.5), (HANDLE + 14.0, 10.0), (160.0, 14.5), (195.0, 12.0), (228.0, 6.5),
            (244.0, 2.2), (LENGTH, 0.2)]
part.loft([section(y, half) for y, half in stations], STEEL, smooth=False)
blade = part.to_object("Knife")

# Through the pommel, a hole for a lanyard.
cutter = Part()
cutter.cylinder("x", 3.6, (6.5, 0.0), -THICK, THICK, STEEL, segments=20)
boolean(blade, cutter.to_object("LanyardHole"))

# The bright ground edges: a thin plate inside the blade near each edge,
# showing only where the grind is thinner than it.
part = Part()
for side in (-1.0, 1.0):
    for (y0, h0), (y1, h1) in zip(stations[1:], stations[2:]):
        part.prism("x", [(y0, side * h0), (y1, side * h1), (y1, side * h1 * 0.72), (y0, side * h0 * 0.72)],
                   -0.35, 0.35, EDGE)
part.to_object("Edges")

# The cord wrap, in turns standing a little proud of each other, between a
# steel band at either end.
part = Part()
turns = 13
pitch = (WRAP[1] - WRAP[0]) / turns
for i in range(turns):
    y = WRAP[0] + i * pitch
    part.prism("y", rounded_polygon([(-3.6, -10.6), (3.6, -10.6), (3.6, 10.6), (-3.6, 10.6)], 2.6, per_corner=3),
               y + 0.4, y + pitch - 0.4, CORD)
    part.prism("y", rounded_polygon([(-3.1, -10.1), (3.1, -10.1), (3.1, 10.1), (-3.1, 10.1)], 2.4, per_corner=3),
               y, y + pitch, CORD)
part.to_object("Wrap")
part = Part()
for y in (WRAP[0] - 3.0, WRAP[1]):
    part.prism("y", rounded_polygon([(-3.9, -11.0), (3.9, -11.0), (3.9, 11.0), (-3.9, 11.0)], 2.8, per_corner=3),
               y, y + 3.0, BAND)
part.to_object("Bands")

empty("MuzzlePoint", (0.0, LENGTH / 2, 0.0))

kit.finish(ROOT, "throwing_knife")
