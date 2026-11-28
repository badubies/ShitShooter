"""Builds the Mammoth, the heavy machine gun: an original belt-fed gun for a
big cartridge, a long dark green receiver under a hinged feed cover with a
rail along it, a fat perforated cooling jacket round the barrel, a big
ammo can under the receiver with the belt running up into the feed port, a
heavy bipod folded along the jacket, a muzzle booster, and a solid stock
with a shoulder rest. The Anvil's heights (rail, bore, sight line) and
irons, so it aims the same: forward on the rail. A mount on the rail for
the reflex, 2x and 3x.

Built for the game like the Anvil (see lmg.py and gunkit.py): metres,
`size` (0.44 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
charging handle on the right), IronSightRear, IronSightFront, AimPoint,
MuzzlePoint, SightMount and Magazine (the ammo can and the end of its
belt: its origin is the top of the can).

Saves art/mammoth.blend and exports assets/models/weapons/mammoth.glb. Run with:
blender --background --factory-startup --python mammoth.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 440.0
TRUE_LENGTH = 1250.0
kit = Kit("Mammoth", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver; the Anvil's heights.
REAR_Y = -250.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
COVER_Z = 48.0
UPPER_TOP = 60.0
RAIL_TOP = 67.0
BORE_Z = 32.0
SIGHT_LINE_Z = RAIL_TOP + 23.0
HALF_WIDTH = 24.0
RECEIVER_FRONT = 300.0
JACKET = (RECEIVER_FRONT, 800.0)
JACKET_RADIUS = 34.0
BOLT_FACE_Y = 270.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 190.0
FRONT_SIGHT_Y = 560.0
FRONT_POST_Y = (FRONT_SIGHT_Y + 9.0, FRONT_SIGHT_Y + 14.0)
APERTURE_RADIUS = 4.4
RING_RADIUS = 5.8
POST_HALF_WIDTH = 3.9
EARS_X = (12.5, 14.5)
SIGHT_MOUNT_Y = 185.0
GRIP_ANGLE = math.radians(18.0)
GRIP_TOP = (70.0, -14.0)
CAN_TOP = (196.0, -14.0)
CAN_HALF_LENGTH = 70.0
CAN_HALF_WIDTH = 34.0
CAN_DEPTH = 120.0

GREEN = kit.material("Receiver", (0.04, 0.055, 0.035), roughness=0.6)
GREEN_DARK = kit.material("ReceiverDark", (0.022, 0.03, 0.018), roughness=0.65)
BLACK = kit.material("Black", (0.025, 0.026, 0.028), roughness=0.5)
CAN = kit.material("Can", (0.07, 0.085, 0.045), roughness=0.7)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
COPPER = kit.material("Copper", (0.45, 0.16, 0.06), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: a long riveted box, the feed port on its left, the port on
# its right, and the charging handle's slot on the right too.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w, -14.0), (w, -14.0), (w, COVER_Z), (-w, COVER_Z)], 0.0, RECEIVER_FRONT, GREEN)
receiver = part.to_object("Receiver")
part = Part()
handle_y = BOLT_FACE_Y - 40.0
part.box(0.0, w + 1.0, 150.0, BOLT_FACE_Y - 4.0, 20.0, 42.0, GREEN)
part.box(w - 5.0, w + 1.0, handle_y - BOLT_TRAVEL - 4.0, handle_y + 9.0, 1.0, 9.0, GREEN)
part.box(-w - 1.0, -w + 6.0, 150.0, 226.0, 24.0, 42.0, GREEN)
boolean(receiver, part.to_object("ReceiverCuts"))
part = Part()
for y in (20.0, 60.0, 260.0, 290.0):
    for z in (-6.0, 40.0):
        for side in (-1.0, 1.0):
            part.cylinder("x", 2.6, (y, z), *sorted((side * w, side * (w + 1.2))), STEEL, segments=10)
part.to_object("Rivets")

# The feed cover, hinged at its back, with the rail along it.
part = Part()
part.prism("y", [(-w + 1.0, COVER_Z), (w - 1.0, COVER_Z), (w - 1.0, UPPER_TOP - 5.0), (w - 6.0, UPPER_TOP),
                 (-w + 6.0, UPPER_TOP), (-w + 1.0, UPPER_TOP - 5.0)], 4.0, RECEIVER_FRONT - 20.0, GREEN_DARK)
part.cylinder("x", 5.0, (8.0, COVER_Z + 2.0), -w - 1.0, w + 1.0, STEEL, segments=14)
rail(part, 10.0, RECEIVER_FRONT - 24.0, UPPER_TOP, RAIL_TOP, BLACK)
part.to_object("FeedCover")

# The cooling jacket: a fat tube, rows of holes along it, a cap at each end;
# the barrel through it and a muzzle booster on its end.
part = Part()
part.cylinder("y", JACKET_RADIUS, (0.0, BORE_Z), *JACKET, GREEN, segments=32)
jacket = part.to_object("Jacket")
part = Part()
for i in range(9):
    y = JACKET[0] + 40.0 + 50.0 * i
    for side in (-1.0, 1.0):
        part.cylinder("x", 7.5, (y, BORE_Z), *sorted((side * 20.0, side * 40.0)), GREEN, segments=12)
    part.cylinder("z", 7.5, (0.0, y + 25.0) if i < 8 else (0.0, y), BORE_Z - 40.0, BORE_Z - 20.0, GREEN, segments=12)
boolean(jacket, part.to_object("JacketHoles"))
part = Part()
for y in (JACKET[0], JACKET[1] - 14.0):
    part.cylinder("y", JACKET_RADIUS + 3.0, (0.0, BORE_Z), y, y + 14.0, GREEN_DARK, segments=32)
part.tube(13.0, 3.6, BOLT_FACE_Y, 920.0, 20.0, BORE_Z, STEEL, segments=22)
part.to_object("Barrel")
part = Part()
part.tube(19.0, 7.0, 910.0, MUZZLE_Y, 50.0, BORE_Z, BLACK, segments=24)
part.cylinder("y", 22.0, (0.0, BORE_Z), MUZZLE_Y - 28.0, MUZZLE_Y - 18.0, BLACK, segments=24)
part.to_object("Booster")

# The front sight's short rail on a clamp on the jacket, and the bipod
# folded along under it.
part = Part()
part.box(-12.0, 12.0, FRONT_SIGHT_Y - 6.0, FRONT_SIGHT_Y + 28.0, BORE_Z + JACKET_RADIUS - 6.0, RAIL_TOP - 7.0,
         GREEN_DARK)
rail(part, FRONT_SIGHT_Y - 6.0, FRONT_SIGHT_Y + 28.0, RAIL_TOP - 7.0, RAIL_TOP, BLACK, half=8.0)
part.to_object("FrontRail")
part = Part()
part.cylinder("y", JACKET_RADIUS + 5.0, (0.0, BORE_Z), JACKET[1] - 60.0, JACKET[1] - 36.0, BLACK, segments=32)
for side in (-1.0, 1.0):
    part.cylinder("y", 6.0, (side * 22.0, BORE_Z - JACKET_RADIUS - 2.0), JACKET[0] + 60.0, JACKET[1] - 48.0, STEEL,
                  segments=12)
    part.prism("y", rounded_rect(side * 22.0 - 10.0, side * 22.0 + 10.0, BORE_Z - JACKET_RADIUS - 12.0,
                                 BORE_Z - JACKET_RADIUS + 6.0, 4.0), JACKET[0] + 40.0, JACKET[0] + 62.0, RUBBER)
part.to_object("Bipod")

# The stock: solid, its comb under the sight line, a hinged shoulder rest
# folded down at its butt, a rubber pad.
STOCK_BACK = REAR_Y + 14.0
part = Part()
part.prism("x", rounded_polygon([(2.0, -14.0), (2.0, 50.0), (STOCK_BACK, 50.0), (STOCK_BACK, -70.0),
                                 (-110.0, -44.0), (-40.0, -20.0)], 8.0), -17.0, 17.0, BLACK)
part.to_object("Stock")
part = Part()
part.prism("y", rounded_rect(-18.0, 18.0, -72.0, 52.0, 6.0), REAR_Y, STOCK_BACK, RUBBER)
part.band([(STOCK_BACK + 2.0, 52.0), (STOCK_BACK - 6.0, 66.0), (STOCK_BACK - 4.0, 72.0)], 6.0, -14.0, 14.0, STEEL)
part.to_object("ButtPad")

# The bolt and the charging handle on the right, low.
part = Part()
part.box(-10.0, 10.0, BOLT_FACE_Y - BOLT_TRAVEL, BOLT_FACE_Y, 20.0, 44.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(10.0, w + 1.5, handle_y, handle_y + 6.0, 2.0, 8.0, STEEL)
part.prism("z", rounded_rect(w + 1.5, w + 16.0, handle_y - 6.0, handle_y + 12.0, 4.0, per_corner=3), 0.0, 10.0,
           BLACK)
part.to_object("ChargingHandle", origin=(w, handle_y + 3.0, 5.0), parent=bolt)

# The grip, the trigger guard and the trigger.
part = Part()
sections = [(8.0, -17.0, 17.0, 13.5, 3.0), (-6.0, -18.0, 18.0, 14.0, 6.0), (-45.0, -18.5, 17.5, 14.5, 7.5),
            (-88.0, -17.5, 17.0, 14.0, 7.5), (-98.0, -19.0, 19.0, 15.5, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], BLACK)
part.band([(122.0, -14.0), (120.0, -38.0), (110.0, -46.0), (92.0, -48.0), (82.0, -38.0)], 5.0, -6.5, 6.5, GREEN)
part.to_object("Grip")
part = Part()
part.band([(100.0, -15.0), (99.3, -21.0), (100.1, -27.0), (102.0, -32.0), (104.8, -35.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 100.0, -15.0))

# The irons: the rear on the cover's rail, the front on the jacket's.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, BLACK)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, BLACK, FRONT_DOT, dot_radius=1.9)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The ammo can: a box with a lid, ribs round it and a carry handle on its
# face, and the end of the belt rising out of its top on the left into the
# feed port, so can and belt drop together.
L, W = CAN_HALF_LENGTH, CAN_HALF_WIDTH
part = Part()
part.prism("z", rounded_rect(-W, W, -L, L, 5.0, per_corner=3), -CAN_DEPTH, -6.0, CAN)
part.prism("z", rounded_rect(-W - 1.5, W + 1.5, -L - 1.5, L + 1.5, 6.0, per_corner=3), -10.0, 0.0, GREEN_DARK)
for z in (-40.0, -80.0):
    part.prism("z", rounded_rect(-W - 1.0, W + 1.0, -L - 1.0, L + 1.0, 5.5, per_corner=3), z - 4.0, z, GREEN_DARK)
part.band([(-30.0, -40.0), (-30.0, -54.0), (30.0, -54.0), (30.0, -40.0)], 4.0, -W - 6.0, -W - 2.0, STEEL)
links = 7
for i in range(links):
    t = i / (links - 1)
    y, z = -10.0 + 4.0 * t, 2.0 + 34.0 * t
    part.box(-W + 4.0, -W + 14.0, y - 22.0, y + 22.0, z, z + 4.0, STEEL)
    part.cylinder("y", 5.5, (-W + 9.0, z + 8.0), y - 20.0, y + 8.0, BRASS, segments=10)
    part.cylinder("y", 3.4, (-W + 9.0, z + 8.0), y + 8.0, y + 20.0, COPPER, segments=10)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *CAN_TOP))

kit.finish(ROOT, "mammoth")
