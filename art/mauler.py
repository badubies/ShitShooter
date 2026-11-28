"""Builds the Mauler, the double barrel: an original side-by-side coach gun,
a silver steel action with dark scroll panels, two short blued barrels on
a hinge with a walnut forend under them and a rib between them carrying a
short rail, a walnut stock with a pistol grip, and two triggers. The
Thresher's heights (rail, bore, sight line) and irons, so it aims the same:
a ghost-ring rear on the rib's rail and a post with an orange dot between
guard ears at the muzzles. A mount on the rail for the reflex and 2x.

Built for the game like the Thresher (see shotgun.py and gunkit.py):
metres, `size` (0.28 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs):
- Break: the barrels, forend, rib, rail and sights, which swing down about
  the hinge pin (its origin) while it is loaded. The sights and their mount
  are on it, so a sight swings with them.
- Shell: a shell at the right barrel's chamber, shown only while one is loaded.
- IronSightRear, IronSightFront, AimPoint, MuzzlePoint, SightMount.

Saves art/mauler.blend and exports assets/models/weapons/mauler.glb. Run with:
blender --background --factory-startup --python mauler.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, empty, ghost_ring, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 280.0
TRUE_LENGTH = 780.0
kit = Kit("Mauler", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the action; the Thresher's heights.
REAR_Y = -260.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
UPPER_TOP = 50.0
RAIL_TOP = 57.0
BORE_Z = 30.0
SIGHT_LINE_Z = 80.0
BARREL_X = 11.5
BARREL_RADIUS = 11.5
ACTION_FRONT = 96.0
BREECH_Y = 72.0
HINGE = (90.0, 2.0)
FOREND_Y = (104.0, 300.0)
REAR_SIGHT_Y = 112.0
FRONT_POST_Y = (500.0, 505.0)
SIGHT_MOUNT_Y = 176.0
APERTURE_RADIUS = 4.6
RING_RADIUS = 6.0
POST_HALF_WIDTH = 5.5
EARS_X = (15.5, 17.5)
GRIP_ANGLE = math.radians(24.0)
GRIP_TOP = (-14.0, -8.0)

SILVER = kit.material("Action", (0.32, 0.32, 0.3), roughness=0.3)
SCROLL = kit.material("Scroll", (0.1, 0.1, 0.095), roughness=0.4)
BLUED = kit.material("Barrels", (0.022, 0.025, 0.032), roughness=0.3)
WALNUT = kit.material("Walnut", (0.16, 0.06, 0.022), roughness=0.55)
CHECKERING = kit.material("Checkering", (0.07, 0.026, 0.01), roughness=0.8)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
HULL = kit.material("Hull", (0.5, 0.04, 0.03), roughness=0.6)
HEAD = kit.material("Head", (0.55, 0.36, 0.09), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The action: a silver block the barrels close against, rounded under, with
# a dark scroll panel on each side, the top lever over its tang, and the
# hinge pin through its front.
part = Part()
part.prism("x", rounded_polygon([(0.0, -14.0), (0.0, 44.0), (BREECH_Y, 46.0), (BREECH_Y, 16.0),
                                 (ACTION_FRONT, 10.0), (ACTION_FRONT, -8.0), (80.0, -18.0), (20.0, -20.0)], 5.0,
                                per_corner=3), -21.0, 21.0, SILVER)
part.to_object("Action")
part = Part()
for side in (-1.0, 1.0):
    part.prism("x", rounded_polygon([(10.0, -12.0), (10.0, 10.0), (64.0, 8.0), (84.0, -2.0), (76.0, -14.0)], 6.0),
               *sorted((side * 20.6, side * 21.4)), SCROLL)
part.cylinder("x", 4.0, HINGE, -22.0, 22.0, STEEL, segments=14)
part.prism("z", rounded_polygon([(-5.0, -10.0), (5.0, -10.0), (14.0, 14.0), (-1.0, 12.0)], 3.0), 44.0, 46.5, STEEL)
part.to_object("ActionDetails")

# The barrels on their hinge: two tubes side by side with a lump under them
# at the breech, the rib between them (and the rail and sights on it), and
# the walnut forend.
part = Part()
for side in (-1.0, 1.0):
    part.tube(BARREL_RADIUS, 9.5, BREECH_Y, MUZZLE_Y, 30.0, BORE_Z, BLUED, segments=22, x=side * BARREL_X)
part.box(-20.0, 20.0, BREECH_Y + 2.0, 118.0, 0.0, BORE_Z, BLUED)
part.prism("y", [(-7.0, BORE_Z + 6.0), (7.0, BORE_Z + 6.0), (7.0, UPPER_TOP - 0.5), (-7.0, UPPER_TOP - 0.5)],
           BREECH_Y + 2.0, MUZZLE_Y - 2.0, BLUED)
part.prism("y", [(-BARREL_X, BORE_Z - 4.0), (BARREL_X, BORE_Z - 4.0), (BARREL_X, BORE_Z - 12.0),
                 (-BARREL_X, BORE_Z - 12.0)], 118.0, MUZZLE_Y - 30.0, BLUED)
rail(part, 106.0, 232.0, UPPER_TOP, RAIL_TOP, BLUED)
part.box(-8.0, 8.0, FRONT_POST_Y[0] - 12.0, FRONT_POST_Y[1] + 10.0, UPPER_TOP - 2.0, RAIL_TOP, BLUED)
barrels = part.to_object("Break", origin=(0.0, *HINGE))
part = Part()
rings = []
for i in range(6):
    y = FOREND_Y[0] + (FOREND_Y[1] - FOREND_Y[0]) * i / 5
    t = i / 5
    half, bottom = 22.0 - 2.0 * t, -6.0 + 4.0 * t
    rings.append([(x, y, z) for x, z in rounded_rect(-half, half, bottom, BORE_Z - 2.0, 8.0, per_corner=4)])
part.loft(rings, WALNUT)
forend = part.to_object("Forend", origin=(0.0, *HINGE), parent=barrels)
part = Part()
for side in (-1.0, 1.0):
    part.prism("x", rounded_polygon([(150.0, 0.0), (150.0, 18.0), (260.0, 18.0), (260.0, 2.0)], 6.0),
               *sorted((side * 21.0, side * 22.5)), CHECKERING)
part.to_object("ForendCheckering", origin=(0.0, *HINGE), parent=barrels)

# The irons and the sights' mount, on the barrels.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, BLUED)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP), parent=barrels)
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, BLUED, FRONT_DOT)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP), parent=barrels)
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z), parent=barrels)
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z), parent=barrels)
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), parent=barrels, scale=kit.scale)

# A shell at the right barrel's breech, 70 mm long: shown only while one is loaded.
part = Part()
part.cylinder("y", 9.8, (BARREL_X, BORE_Z), BREECH_Y - 6.0, BREECH_Y + 50.0, HULL, segments=16)
part.cylinder("y", 10.4, (BARREL_X, BORE_Z), BREECH_Y - 14.0, BREECH_Y - 6.0, HEAD, segments=16)
part.to_object("Shell", origin=(BARREL_X, BREECH_Y, BORE_Z))

# The walnut stock: a straight comb under the sight line, a pistol grip at
# its wrist, checkering on the grip, and a rubber butt pad.
STOCK_BACK = REAR_Y + 16.0


def stock_section(y):
    t = (0.0 - y) / (0.0 - STOCK_BACK)
    top, bottom, half = 44.0 - 4.0 * t, -16.0 - 48.0 * t, 15.0 + 2.0 * t
    right = [(half - 5.0, bottom), (half - 1.5, bottom + 1.5), (half, bottom + 6.0), (half, top - 14.0),
             (half - 2.0, top - 8.0), (8.0, top - 1.5), (5.5, top)]
    return [(x, y, z) for x, z in right + [(-x, z) for x, z in reversed(right)]]


part = Part()
part.loft([stock_section(-1.0 + (STOCK_BACK + 1.0) * i / 8) for i in range(9)], WALNUT)
sections = [(10.0, -16.0, 15.0, 13.0, 4.0), (-6.0, -17.0, 15.5, 13.5, 6.0), (-44.0, -17.5, 16.0, 14.0, 7.0),
            (-78.0, -17.0, 16.5, 14.0, 7.0), (-86.0, -18.5, 18.0, 15.0, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], WALNUT)
part.to_object("Stock")
part = Part()
for side in (-1.0, 1.0):
    part.loft([[on_grip(x, u, v) for x, u in rounded_rect(*sorted((side * 13.0, side * 14.8)), -13.0, 12.0, 1.0,
                                                           per_corner=2)]
               for v in (-14.0, -70.0)], CHECKERING)
part.prism("y", rounded_rect(-17.5, 17.5, -66.0, 40.0, 6.0), REAR_Y, STOCK_BACK, RUBBER)
part.to_object("StockDetails")

# The trigger guard and two triggers, one for each barrel.
part = Part()
part.band([(58.0, -12.0), (56.0, -32.0), (46.0, -40.0), (18.0, -40.0), (8.0, -30.0), (8.0, -14.0)], 4.5, -6.0, 6.0, SILVER)
part.to_object("TriggerGuard")
part = Part()
for y in (28.0, 42.0):
    part.band([(y, -18.0), (y - 0.7, -24.0), (y + 0.1, -30.0), (y + 2.0, -34.0)], 4.0, -2.8, 2.8, STEEL)
part.to_object("Trigger", origin=(0.0, 28.0, -18.0))

kit.finish(ROOT, "mauler")
