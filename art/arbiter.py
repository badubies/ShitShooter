"""Builds the Arbiter, the heavy marksman's rifle: an original semi-automatic
chassis rifle for a big cartridge, an olive drab chassis from the stock to
the end of an angular vented handguard, a black receiver and rail on it, a
heavy fluted barrel ending in a long suppressor, a folded bipod, a short
10-round magazine, and a chassis stock with a raised cheek piece and a
monopod under the butt. The Warden's heights (rail, bore, sight line) and
irons, so it aims the same: forward on the rail, so the stock stays out of
the aimed view. A mount on the rail for the reflex, 2x, 3x and scope.

Built for the game like the Warden (see dmr.py and gunkit.py): metres,
`size` (0.4 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
charging handle on the left), IronSightRear, IronSightFront, AimPoint,
MuzzlePoint, SightMount and Magazine.

Saves art/arbiter.blend and exports assets/models/weapons/arbiter.glb. Run with:
blender --background --factory-startup --python arbiter.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, circle, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 400.0
TRUE_LENGTH = 1120.0
kit = Kit("Arbiter", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver; the Warden's heights.
REAR_Y = -280.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
UPPER_TOP = 52.0
RAIL_TOP = 59.0
BORE_Z = 31.0
SIGHT_LINE_Z = RAIL_TOP + 23.0
HALF_WIDTH = 17.0
RECEIVER_FRONT = 250.0
HANDGUARD_FRONT = 580.0
SUPPRESSOR = (660.0, MUZZLE_Y)
SUPPRESSOR_RADIUS = 21.0
BOLT_FACE_Y = 236.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 190.0
FRONT_SIGHT_Y = 540.0
FRONT_POST_Y = (FRONT_SIGHT_Y + 9.0, FRONT_SIGHT_Y + 14.0)
APERTURE_RADIUS = 4.4
RING_RADIUS = 5.8
POST_HALF_WIDTH = 3.9
EARS_X = (12.5, 14.5)
SIGHT_MOUNT_Y = 185.0
GRIP_ANGLE = math.radians(16.0)
GRIP_TOP = (96.0, -12.0)
MAGAZINE_TOP = (186.0, JOINT_Z)
MAGAZINE_LENGTH = 92.0
MAGAZINE_HALF_DEPTH = 40.0

OD = kit.material("Chassis", (0.06, 0.07, 0.035), roughness=0.65)
OD_DARK = kit.material("ChassisDark", (0.03, 0.036, 0.018), roughness=0.7)
RECEIVER = kit.material("Receiver", (0.028, 0.030, 0.033), roughness=0.38)
MAG = kit.material("Magazine", (0.04, 0.041, 0.044), roughness=0.6)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
CAN = kit.material("Suppressor", (0.04, 0.042, 0.045), roughness=0.5)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
COPPER = kit.material("Copper", (0.45, 0.16, 0.06), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: a black block on the chassis, the port on the right, the
# handle's slot on the left.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w + 2.0, JOINT_Z), (w - 2.0, JOINT_Z), (w - 2.0, UPPER_TOP - 4.0), (w - 6.0, UPPER_TOP),
                 (-w + 6.0, UPPER_TOP), (-w + 2.0, UPPER_TOP - 4.0)], 0.0, RECEIVER_FRONT, RECEIVER)
upper = part.to_object("Receiver")
part = Part()
handle_y = BOLT_FACE_Y - 20.0
part.box(0.0, w + 1.0, 150.0, BOLT_FACE_Y - 4.0, 23.0, 40.0, RECEIVER)
part.box(-w - 1.0, -w + 7.0, handle_y - BOLT_TRAVEL - 3.0, handle_y + 9.0, 32.0, 39.0, RECEIVER)
boolean(upper, part.to_object("ReceiverCuts"))

# The chassis: from the back of the receiver to the end of the handguard,
# angular, the magazine well open in its floor, the handguard vented.
d = MAGAZINE_HALF_DEPTH
well = (MAGAZINE_TOP[0] - d - 1.0, MAGAZINE_TOP[0] + d + 3.0)
part = Part()
part.prism("x", rounded_polygon([(-4.0, JOINT_Z), (RECEIVER_FRONT, JOINT_Z), (RECEIVER_FRONT, 44.0),
                                 (HANDGUARD_FRONT, 44.0), (HANDGUARD_FRONT, 0.0), (HANDGUARD_FRONT - 20.0, -10.0),
                                 (well[1] + 10.0, -10.0), (well[1], -26.0), (well[0], -26.0), (well[0] - 10.0, -14.0),
                                 (40.0, -14.0), (-4.0, -4.0)], 4.0, per_corner=3), -w - 2.0, w + 2.0, OD)
chassis = part.to_object("Chassis")
part = Part()
part.box(-12.6, 12.6, *well, -30.0, JOINT_Z - 2.0, OD)
for i in range(6):
    y0 = RECEIVER_FRONT + 22.0 + 50.0 * i
    for side in (-1.0, 1.0):
        part.prism("x", [(y0, 8.0), (y0 + 30.0, 8.0), (y0 + 38.0, 34.0), (y0 + 8.0, 34.0)],
                   *sorted((side * 10.0, side * (w + 4.0))), OD)
boolean(chassis, part.to_object("ChassisCuts"))
part = Part()
rail(part, 4.0, HANDGUARD_FRONT - 4.0, UPPER_TOP, RAIL_TOP, RECEIVER)
part.box(-7.0, 7.0, RECEIVER_FRONT, HANDGUARD_FRONT - 4.0, 44.0, UPPER_TOP, RECEIVER)
part.to_object("Rail")

# The barrel, heavy and fluted, and the suppressor on its end.
part = Part()
part.cylinder("y", 12.5, (0.0, BORE_Z), BOLT_FACE_Y, SUPPRESSOR[0] + 10.0, STEEL, segments=24)
barrel = part.to_object("Barrel")
part = Part()
for k in range(6):
    a = math.radians(60.0 * k)
    c, s = math.cos(a), math.sin(a)
    flute = [(c * r + s * u, BORE_Z + s * r - c * u) for r, u in ((10.8, -2.2), (10.8, 2.2), (13.5, 2.2),
                                                                     (13.5, -2.2))]
    part.prism("y", flute, HANDGUARD_FRONT + 6.0, SUPPRESSOR[0] - 6.0, STEEL)
boolean(barrel, part.to_object("BarrelFlutes"))
part = Part()
part.tube(SUPPRESSOR_RADIUS, 4.5, SUPPRESSOR[0], SUPPRESSOR[1], 12.0, BORE_Z, CAN, segments=28)
for y in (SUPPRESSOR[0] + 4.0, SUPPRESSOR[1] - 10.0):
    part.cylinder("y", SUPPRESSOR_RADIUS + 1.0, (0.0, BORE_Z), y, y + 6.0, RECEIVER, segments=28)
part.to_object("Suppressor")

# The bipod, folded along the bottom of the handguard.
part = Part()
part.box(-12.0, 12.0, HANDGUARD_FRONT - 40.0, HANDGUARD_FRONT - 18.0, -18.0, -8.0, RECEIVER)
for side in (-1.0, 1.0):
    part.cylinder("y", 4.0, (side * 8.0, -22.0), RECEIVER_FRONT + 60.0, HANDGUARD_FRONT - 28.0, STEEL, segments=10)
    part.prism("y", rounded_rect(side * 8.0 - 6.0, side * 8.0 + 6.0, -28.0, -18.0, 3.0), RECEIVER_FRONT + 48.0,
               RECEIVER_FRONT + 62.0, RUBBER)
part.to_object("Bipod")

# The stock: a chassis stock, a skeleton frame in the drab, a raised cheek
# piece on posts, a monopod under the butt and a rubber pad.
STOCK_BACK = REAR_Y + 14.0
part = Part()
part.prism("x", rounded_polygon([(-2.0, -4.0), (-2.0, 30.0), (-60.0, 30.0), (STOCK_BACK, 26.0),
                                 (STOCK_BACK, -60.0), (-120.0, -40.0), (-40.0, -14.0)], 6.0), -12.0, 12.0, OD)
stock = part.to_object("Stock")
part = Part()
part.prism("x", rounded_polygon([(-50.0, -6.0), (-50.0, 14.0), (-200.0, 12.0), (-200.0, -40.0), (-130.0, -28.0)],
                                8.0), -16.0, 16.0, OD)
boolean(stock, part.to_object("StockHole"))
part = Part()
part.prism("y", rounded_rect(-11.0, 11.0, 36.0, 47.0, 4.0), -190.0, -50.0, OD_DARK)
for y in (-170.0, -80.0):
    part.cylinder("z", 3.5, (0.0, y), 28.0, 37.0, STEEL, segments=10)
part.cylinder("z", 6.0, (0.0, -225.0), -80.0, -56.0, STEEL, segments=14)
part.cylinder("z", 9.0, (0.0, -225.0), -86.0, -80.0, RUBBER, segments=16)
part.prism("y", rounded_rect(-15.0, 15.0, -64.0, 30.0, 5.0), REAR_Y, STOCK_BACK, RUBBER)
part.to_object("StockFittings")

# The bolt and the charging handle on the left.
part = Part()
part.box(-8.0, 8.0, BOLT_FACE_Y - BOLT_TRAVEL + 2.0, BOLT_FACE_Y, 22.0, 40.0, STEEL)
part.box(8.0, 8.8, BOLT_FACE_Y - 10.0, BOLT_FACE_Y, 29.0, 34.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(-w - 1.5, -8.0, handle_y, handle_y + 6.0, 33.0, 38.0, STEEL)
part.cylinder("x", 7.0, (handle_y + 3.0, 35.5), -w - 16.0, -w - 2.0, RECEIVER, segments=14)
part.to_object("ChargingHandle", origin=(-w, handle_y + 3.0, 35.5), parent=bolt)

# The grip, the trigger guard (part of the chassis' lines) and the trigger.
part = Part()
sections = [(8.0, -17.0, 17.0, 13.0, 3.0), (-6.0, -18.0, 18.0, 13.5, 6.0), (-45.0, -18.5, 17.5, 14.0, 7.5),
            (-86.0, -17.5, 17.0, 13.5, 7.5), (-96.0, -19.0, 19.0, 15.0, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], OD_DARK)
part.band([(well[0] - 4.0, -14.0), (well[0] - 6.0, -36.0), (well[0] - 16.0, -44.0), (118.0, -44.0),
           (103.0, -34.0)], 5.0, -6.0, 6.0, OD)
part.to_object("Grip")
part = Part()
part.band([(128.0, -14.0), (127.3, -20.0), (128.1, -26.0), (130.0, -31.0), (132.8, -34.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 128.0, -14.0))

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

# The magazine: short, steel, for ten big rounds.
part = Part()
part.prism("z", rounded_rect(-12.0, 12.0, -d, d, 3.0, per_corner=3), -MAGAZINE_LENGTH, -4.0, MAG)
part.prism("z", rounded_rect(-8.0, 8.0, -d + 2.0, d - 4.0, 2.0, per_corner=3), -4.0, 0.0, STEEL)
part.cylinder("y", 6.0, (0.0, -0.5), -d + 3.0, 22.0, BRASS)
part.prism("y", circle((0.0, -0.5), 3.6, 16), 22.0, 36.0, COPPER)
part.prism("z", rounded_rect(-13.5, 13.5, -d - 2.0, d + 3.0, 3.5, per_corner=3), -MAGAZINE_LENGTH - 7.0,
           -MAGAZINE_LENGTH, OD_DARK)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP))

kit.finish(ROOT, "arbiter")
