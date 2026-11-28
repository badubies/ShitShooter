"""Builds the Ranger, the light marksman's rifle: an original lightweight
semi-automatic, a black receiver under one full-length rail, a slim round
handguard in light grey with rows of slots, a straight 25-round magazine, a
slim barrel and a long ported flash hider, and a skeleton stock on a tube:
a grey cheek bar over a lower strut to a rubber butt pad. The Warden's
heights (rail, bore, sight line) and irons, so it aims the same: forward on
the rail, so the stock stays out of the aimed view. A mount on the rail
for the reflex, 2x and 3x.

Built for the game like the Warden (see dmr.py and gunkit.py): metres,
`size` (0.36 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
charging handle on the left), IronSightRear, IronSightFront, AimPoint,
MuzzlePoint, SightMount and Magazine.

Saves art/ranger.blend and exports assets/models/weapons/ranger.glb. Run with:
blender --background --factory-startup --python ranger.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, circle, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 360.0
TRUE_LENGTH = 960.0
kit = Kit("Ranger", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the upper; the Warden's heights.
REAR_Y = -250.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
UPPER_TOP = 52.0
RAIL_TOP = 59.0
BORE_Z = 31.0
SIGHT_LINE_Z = RAIL_TOP + 23.0
HALF_WIDTH = 16.0
UPPER_FRONT = 250.0
HANDGUARD_FRONT = 560.0
HANDGUARD_RADIUS = 21.0
BOLT_FACE_Y = 228.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 190.0
FRONT_SIGHT_Y = 526.0
FRONT_POST_Y = (FRONT_SIGHT_Y + 9.0, FRONT_SIGHT_Y + 14.0)
APERTURE_RADIUS = 4.4
RING_RADIUS = 5.8
POST_HALF_WIDTH = 3.9
EARS_X = (12.5, 14.5)
SIGHT_MOUNT_Y = 185.0
GRIP_ANGLE = math.radians(20.0)
GRIP_TOP = (92.0, -6.0)
MAGAZINE_TOP = (176.0, JOINT_Z)
MAGAZINE_RAKE = math.radians(2.0)
MAGAZINE_LENGTH = 150.0
MAGAZINE_HALF_DEPTH = 33.0

RECEIVER = kit.material("Receiver", (0.028, 0.030, 0.033), roughness=0.38)
GREY = kit.material("Cerakote", (0.17, 0.175, 0.18), roughness=0.6)
POLYMER = kit.material("Polymer", (0.05, 0.051, 0.055), roughness=0.8)
MAG = kit.material("Magazine", (0.045, 0.046, 0.05), roughness=0.7)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
COPPER = kit.material("Copper", (0.45, 0.16, 0.06), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The upper: chamfered, the port on the right, the handle's slot on the left.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w, JOINT_Z), (w, JOINT_Z), (w, UPPER_TOP - 4.0), (w - 4.0, UPPER_TOP), (-w + 4.0, UPPER_TOP),
                 (-w, UPPER_TOP - 4.0)], 0.0, UPPER_FRONT, RECEIVER)
upper = part.to_object("Upper")
part = Part()
handle_y = BOLT_FACE_Y - 16.0
part.box(0.0, w + 1.0, 150.0, BOLT_FACE_Y - 4.0, 23.0, 39.0, RECEIVER)
part.box(-w - 1.0, -w + 5.0, handle_y - BOLT_TRAVEL - 3.0, handle_y + 9.0, 31.0, 38.0, RECEIVER)
boolean(upper, part.to_object("UpperCuts"))

# The lower, its magazine well flared at the bottom.
d = MAGAZINE_HALF_DEPTH
well = (MAGAZINE_TOP[0] - d - 2.0, MAGAZINE_TOP[0] + d + 4.0)
part = Part()
part.prism("x", [(0.0, JOINT_Z), (well[1] + 12.0, JOINT_Z), (well[1] + 12.0, 2.0), (well[1], -4.0), (well[1], -24.0),
                 (well[1] + 4.0, -30.0), (well[0] - 4.0, -30.0), (well[0], -24.0), (well[0], -6.0), (20.0, -6.0),
                 (6.0, -2.0), (0.0, 6.0)], -w + 2.0, w - 2.0, POLYMER)
lower = part.to_object("Lower")
part = Part()
part.box(-11.6, 11.6, *well, -36.0, -4.0, POLYMER)
boolean(lower, part.to_object("MagazineWell"))

# The handguard: slim and round, three rows of slots along it.
part = Part()
part.cylinder("y", HANDGUARD_RADIUS, (0.0, BORE_Z), UPPER_FRONT, HANDGUARD_FRONT, GREY, segments=28)
handguard = part.to_object("Handguard")
part = Part()
for i in range(8):
    y0 = UPPER_FRONT + 18.0 + 36.0 * i
    for angle in (0.0, math.pi, -math.pi / 2):
        cx, cz = math.cos(angle), math.sin(angle)
        if abs(cx) > 0.5:
            part.prism("x", rounded_rect(y0, y0 + 22.0, BORE_Z - 5.0, BORE_Z + 5.0, 4.0),
                       *sorted((cx * 14.0, cx * 26.0)), GREY)
        else:
            part.prism("z", rounded_rect(-5.0, 5.0, y0, y0 + 22.0, 4.0), BORE_Z - 26.0, BORE_Z - 14.0, GREY)
boolean(handguard, part.to_object("HandguardSlots"))
part = Part()
part.box(-7.0, 7.0, UPPER_FRONT - 2.0, HANDGUARD_FRONT - 2.0, BORE_Z + HANDGUARD_RADIUS - 3.0, UPPER_TOP + 0.5,
         RECEIVER)
rail(part, 4.0, HANDGUARD_FRONT - 2.0, UPPER_TOP, RAIL_TOP, RECEIVER)
part.to_object("Rail")

# The barrel, slim, and a long flash hider ported along its top.
part = Part()
part.tube(8.5, 2.9, BOLT_FACE_Y, 650.0, 20.0, BORE_Z, STEEL)
part.to_object("Barrel")
part = Part()
part.tube(10.5, 4.0, 640.0, MUZZLE_Y, 50.0, BORE_Z, STEEL, segments=22)
hider = part.to_object("FlashHider")
part = Part()
for i in range(4):
    y = 660.0 + 12.0 * i
    for x in (-3.5, 3.5):
        part.cylinder("z", 1.8, (x, y), BORE_Z, BORE_Z + 14.0, STEEL, segments=10)
boolean(hider, part.to_object("FlashHiderPorts"))

# The stock: a tube from the back of the receiver, and on it a skeleton of
# a grey cheek bar over a lower strut, joined at a rubber butt pad.
STOCK_BACK = REAR_Y + 12.0
part = Part()
part.cylinder("y", 14.0, (0.0, BORE_Z - 3.0), STOCK_BACK + 20.0, 0.0, RECEIVER, segments=20)
part.box(-14.0, 14.0, -2.0, 0.0, 6.0, 48.0, RECEIVER)
part.to_object("StockTube")
part = Part()
part.prism("x", rounded_polygon([(-30.0, BORE_Z + 6.0), (-30.0, 46.0), (STOCK_BACK, 44.0), (STOCK_BACK, 28.0),
                                 (-150.0, 32.0)], 5.0), -10.0, 10.0, GREY)
part.band([(-40.0, BORE_Z - 14.0), (-130.0, -20.0), (STOCK_BACK + 4.0, -52.0)], 10.0, -9.0, 9.0, GREY)
part.prism("x", rounded_polygon([(STOCK_BACK + 10.0, -60.0), (STOCK_BACK + 10.0, 46.0), (STOCK_BACK, 46.0),
                                 (STOCK_BACK, -60.0)], 3.0), -15.0, 15.0, GREY)
part.prism("y", rounded_rect(-15.0, 15.0, -62.0, 44.0, 5.0), REAR_Y, STOCK_BACK, RUBBER)
part.to_object("Stock")

# The bolt, showing through the port, and the charging handle on the left.
part = Part()
part.box(-8.0, 8.0, BOLT_FACE_Y - BOLT_TRAVEL + 2.0, BOLT_FACE_Y, 22.0, 39.0, STEEL)
part.box(8.0, 8.8, BOLT_FACE_Y - 10.0, BOLT_FACE_Y, 29.0, 34.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(-w - 1.5, -8.0, handle_y, handle_y + 6.0, 32.0, 37.0, STEEL)
part.prism("z", rounded_rect(-w - 13.0, -w - 1.5, handle_y - 4.0, handle_y + 10.0, 3.0, per_corner=3), 30.0, 39.0,
           RECEIVER)
part.to_object("ChargingHandle", origin=(-w, handle_y + 3.0, 34.5), parent=bolt)

# The grip, the trigger guard and the trigger.
part = Part()
sections = [(6.0, -17.0, 16.0, 12.0, 3.0), (-6.0, -18.0, 17.0, 13.0, 6.0), (-45.0, -18.5, 16.5, 13.5, 7.5),
            (-88.0, -17.5, 16.0, 13.0, 7.5), (-98.0, -19.0, 18.0, 14.0, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], POLYMER)
part.band([(well[0] + 2.0, -20.0), (well[0], -30.0), (well[0] - 6.0, -36.0), (well[0] - 16.0, -38.0), (104.0, -38.0),
           (95.0, -31.0)], 4.5, -6.0, 6.0, POLYMER)
part.to_object("Grip")
part = Part()
part.band([(120.0, -7.0), (119.3, -13.0), (120.1, -19.0), (122.0, -24.0), (124.8, -27.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 120.0, -7.0))

# The irons, the Warden's, forward on the rail.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, RECEIVER)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, RECEIVER, FRONT_DOT, dot_radius=1.9)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The magazine: straight polymer, a window down its side, a round in its lips.
part = Part()
part.prism("z", rounded_rect(-11.0, 11.0, -d, d, 3.0, per_corner=3), -MAGAZINE_LENGTH, -4.0, MAG)
for side in (-1.0, 1.0):
    part.box(*sorted((side * 10.6, side * 11.4)), -d + 10.0, -d + 16.0, -MAGAZINE_LENGTH + 20.0, -20.0, BRASS)
part.prism("z", rounded_rect(-7.5, 7.5, -d + 2.0, d - 4.0, 2.0, per_corner=3), -4.0, 0.0, STEEL)
part.cylinder("y", 4.8, (0.0, -0.5), -d + 3.0, 16.0, BRASS)
part.prism("y", circle((0.0, -0.5), 2.9, 16), 16.0, 26.0, COPPER)
part.prism("z", rounded_rect(-12.5, 12.5, -d - 2.0, d + 3.0, 3.5, per_corner=3), -MAGAZINE_LENGTH - 6.0,
           -MAGAZINE_LENGTH, POLYMER)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP), rotation=(MAGAZINE_RAKE, 0.0, 0.0))

kit.finish(ROOT, "ranger")
