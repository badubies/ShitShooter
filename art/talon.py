"""Builds the Talon, the battle rifle: an original full-power rifle, a long
blued steel receiver with a rail along its top, a walnut handguard with
cooling vents and a walnut stock with a straight comb, a straight 20-round
box magazine, a long barrel with a gas block and a slotted muzzle brake.
The Kestrel's heights (rail, bore, sight line) and irons, so it aims the
same: a ghost-ring rear and a post with an orange dot between guard ears,
the front one on a short rail on the gas block. A mount on the receiver's
rail for the reflex, 2x and 3x.

Built for the game like the Kestrel (see rifle.py and gunkit.py): metres,
`size` (0.34 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
charging handle on the left), IronSightRear, IronSightFront, AimPoint,
MuzzlePoint, SightMount and Magazine.

Saves art/talon.blend and exports assets/models/weapons/talon.glb. Run with:
blender --background --factory-startup --python talon.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, circle, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 340.0
TRUE_LENGTH = 1010.0
kit = Kit("Talon", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver.
REAR_Y = -250.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
UPPER_TOP = 50.0
RAIL_TOP = 57.0
BORE_Z = 30.0
SIGHT_LINE_Z = 80.0
HALF_WIDTH = 15.0
RECEIVER_FRONT = 300.0
HANDGUARD_FRONT = 520.0
GAS_Y = (528.0, 572.0)
BOLT_FACE_Y = 262.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 24.0
FRONT_POST_Y = (548.0, 553.0)
SIGHT_MOUNT_Y = 90.0
APERTURE_RADIUS = 4.6
RING_RADIUS = 6.0
POST_HALF_WIDTH = 4.5
EARS_X = (14.5, 16.5)
GRIP_ANGLE = math.radians(22.0)
GRIP_TOP = (108.0, -8.0)
MAGAZINE_TOP = (200.0, JOINT_Z)
MAGAZINE_RAKE = math.radians(6.0)
MAGAZINE_LENGTH = 150.0
MAGAZINE_HALF_DEPTH = 36.0

STEEL_BLUE = kit.material("Receiver", (0.03, 0.033, 0.04), roughness=0.3)
WALNUT = kit.material("Walnut", (0.16, 0.06, 0.022), roughness=0.55)
WALNUT_DARK = kit.material("WalnutDark", (0.08, 0.03, 0.012), roughness=0.6)
MAG = kit.material("Magazine", (0.035, 0.036, 0.04), roughness=0.55)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
COPPER = kit.material("Copper", (0.45, 0.16, 0.06), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: one long steel box, chamfered along the top, with the
# magazine well below it and the port on the right.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w, -8.0), (w, -8.0), (w, UPPER_TOP - 4.0), (w - 4.0, UPPER_TOP), (-w + 4.0, UPPER_TOP),
                 (-w, UPPER_TOP - 4.0)], 0.0, RECEIVER_FRONT, STEEL_BLUE)
receiver = part.to_object("Receiver")
part = Part()
handle_y = BOLT_FACE_Y - 30.0
well = (MAGAZINE_TOP[0] - MAGAZINE_HALF_DEPTH - 1.0, MAGAZINE_TOP[0] + MAGAZINE_HALF_DEPTH + 3.0)
part.box(0.0, w + 1.0, 150.0, BOLT_FACE_Y - 4.0, 22.0, 40.0, STEEL_BLUE)
part.box(-w - 1.0, -w + 5.0, handle_y - BOLT_TRAVEL - 4.0, handle_y + 9.0, 30.0, 37.0, STEEL_BLUE)
part.box(-13.2, 13.2, *well, -12.0, JOINT_Z + 0.5, STEEL_BLUE)
for i in range(3):
    part.box(-w - 1.0, w + 1.0, 20.0 + 14.0 * i, 26.0 + 14.0 * i, -9.0, -5.0, STEEL_BLUE)
boolean(receiver, part.to_object("ReceiverCuts"))
# The magazine well under it, flared, open at the bottom.
part = Part()
part.prism("x", [(well[0] - 4.0, -7.0), (well[1] + 4.0, -7.0), (well[1] + 6.0, -28.0), (well[0] - 6.0, -28.0)],
           -w + 1.0, w - 1.0, STEEL_BLUE)
magwell = part.to_object("MagazineWell")
part = Part()
part.box(-13.2, 13.2, *well, -30.0, -6.0, STEEL_BLUE)
boolean(magwell, part.to_object("MagazineWellCut"))

part = Part()
rail(part, 4.0, RECEIVER_FRONT - 4.0, UPPER_TOP, RAIL_TOP, STEEL_BLUE)
part.to_object("Rail")

# The walnut handguard: rounded, tapering forward, its top under the bore
# line, with vents along each side and a steel cap at its front.
part = Part()
rings = []
for i in range(7):
    y = RECEIVER_FRONT + (HANDGUARD_FRONT - RECEIVER_FRONT) * i / 6
    t = i / 6
    half, bottom, top = 22.0 - 3.0 * t, 0.0 + 4.0 * t, 44.0 - 2.0 * t
    rings.append([(x, y, z) for x, z in rounded_rect(-half, half, bottom, top, 9.0, per_corner=4)])
part.loft(rings, WALNUT)
handguard = part.to_object("Handguard")
part = Part()
for i in range(5):
    y0 = RECEIVER_FRONT + 26.0 + 36.0 * i
    for side in (-1.0, 1.0):
        part.prism("x", rounded_rect(y0, y0 + 22.0, 26.0, 34.0, 4.0), *sorted((side * 14.0, side * 26.0)), WALNUT)
boolean(handguard, part.to_object("HandguardVents"))
part = Part()
part.prism("y", rounded_rect(-19.5, 19.5, 4.0, 42.0, 8.0), HANDGUARD_FRONT, HANDGUARD_FRONT + 6.0, STEEL_BLUE)
part.prism("y", rounded_rect(-22.5, 22.5, -0.5, 44.5, 9.5), RECEIVER_FRONT - 2.0, RECEIVER_FRONT + 4.0, STEEL_BLUE)
part.to_object("HandguardCaps")

# The barrel, the gas block with the front sight's short rail on it, and a
# slotted muzzle brake.
part = Part()
part.box(-7.0, 7.0, 230.0, BOLT_FACE_Y + 4.0, 22.0, 38.0, STEEL)
part.tube(9.5, 3.1, BOLT_FACE_Y, 690.0, 20.0, BORE_Z, STEEL)
part.to_object("Barrel")
part = Part()
part.box(-11.0, 11.0, *GAS_Y, BORE_Z - 12.0, UPPER_TOP, STEEL_BLUE)
part.cylinder("y", 6.0, (0.0, BORE_Z - 16.0), HANDGUARD_FRONT, GAS_Y[1], STEEL_BLUE, segments=14)
rail(part, GAS_Y[0], GAS_Y[1], UPPER_TOP, RAIL_TOP, STEEL_BLUE)
part.to_object("GasBlock")
part = Part()
part.prism("y", rounded_rect(-12.0, 12.0, BORE_Z - 11.0, BORE_Z + 11.0, 4.0), 680.0, MUZZLE_Y, STEEL)
brake = part.to_object("MuzzleBrake")
part = Part()
for i in range(3):
    y0 = 694.0 + 20.0 * i
    part.box(-14.0, 14.0, y0, y0 + 10.0, BORE_Z - 6.0, BORE_Z + 6.0, STEEL)
part.cylinder("y", 4.5, (0.0, BORE_Z), MUZZLE_Y - 60.0, MUZZLE_Y + 1.0, STEEL, segments=16)
boolean(brake, part.to_object("BrakePorts"))

# The walnut stock: a straight comb level with the receiver's top, a
# pistol grip at its wrist (part of the grip below), a steel butt plate.
STOCK_BACK = REAR_Y + 10.0


def stock_section(y):
    t = (0.0 - y) / (0.0 - STOCK_BACK)
    top, bottom, half = 46.0 - 6.0 * t, -14.0 - 50.0 * t, 14.0 + 3.0 * t
    right = [(half - 5.0, bottom), (half - 1.5, bottom + 1.5), (half, bottom + 6.0), (half, top - 14.0),
             (half - 2.0, top - 8.0), (8.0, top - 1.5), (5.5, top)]
    return [(x, y, z) for x, z in right + [(-x, z) for x, z in reversed(right)]]


part = Part()
part.loft([stock_section(-2.0 + (STOCK_BACK + 2.0) * i / 8) for i in range(9)], WALNUT)
stock = part.to_object("Stock")
part = Part()
for side in (-1.0, 1.0):
    part.prism("x", rounded_polygon([(-60.0, -6.0), (-60.0, 22.0), (-170.0, 18.0), (-170.0, -26.0)], 10.0),
               *sorted((side * 14.5, side * 20.0)), WALNUT)
boolean(stock, part.to_object("StockCuts"))
part = Part()
for side in (-1.0, 1.0):
    part.prism("x", rounded_polygon([(-64.0, -2.0), (-64.0, 18.0), (-166.0, 14.0), (-166.0, -22.0)], 9.0),
               *sorted((side * 14.0, side * 15.5)), WALNUT_DARK)
part.prism("y", rounded_rect(-17.5, 17.5, -65.0, 41.0, 5.0), REAR_Y, STOCK_BACK, STEEL_BLUE)
part.cylinder("x", 4.0, (-2.0, 20.0), -19.0, 19.0, STEEL, segments=12)
part.to_object("StockFittings")

# The grip, the trigger guard, and the trigger.
part = Part()
sections = [(6.0, -18.0, 15.0, 12.0, 3.0), (-6.0, -19.0, 16.0, 13.0, 6.0), (-45.0, -19.0, 16.0, 13.5, 7.5),
            (-86.0, -18.0, 15.5, 13.0, 7.5), (-96.0, -19.5, 17.5, 14.5, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], WALNUT)
part.band([(152.0, -4.0), (152.0, -30.0), (146.0, -38.0), (134.0, -41.0), (118.0, -41.0), (110.0, -30.0)], 4.5,
          -6.0, 6.0, STEEL_BLUE)
part.to_object("Grip")
part = Part()
part.band([(136.0, -9.0), (135.3, -15.0), (136.1, -21.0), (138.0, -26.0), (140.8, -29.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 136.0, -9.0))

# The bolt, showing through the port, and the charging handle on the left.
part = Part()
part.box(-8.0, 8.0, BOLT_FACE_Y - BOLT_TRAVEL + 2.0, BOLT_FACE_Y, 21.0, 39.0, STEEL)
part.box(8.0, 8.8, BOLT_FACE_Y - 10.0, BOLT_FACE_Y, 28.0, 33.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(-w - 1.5, -8.0, handle_y, handle_y + 6.0, 31.0, 36.0, STEEL)
part.cylinder("x", 6.5, (handle_y + 3.0, 33.5), -w - 15.0, -w - 1.5, STEEL_BLUE, segments=14)
part.to_object("ChargingHandle", origin=(-w, handle_y + 3.0, 33.5), parent=bolt)

# Sling swivels under the stock and the handguard.
part = Part()
for y, z in ((-200.0, -56.0), (480.0, 2.0)):
    part.ring("x", (y, z - 6.0), 3.0, 5.5, -1.5, 1.5, STEEL, segments=14)
    part.box(-3.0, 3.0, y - 4.0, y + 4.0, z - 2.0, z + 1.0, STEEL)
part.to_object("SlingSwivels")

# The irons: the rear on the receiver's rail, the front on the gas block's.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, STEEL_BLUE)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, STEEL_BLUE, FRONT_DOT)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The magazine: a straight steel box for a big cartridge, ribbed along its
# sides, with the top round in its lips; turned onto its rake.
d = MAGAZINE_HALF_DEPTH
part = Part()
part.prism("z", rounded_rect(-12.0, 12.0, -d, d, 3.0, per_corner=3), -MAGAZINE_LENGTH, -4.0, MAG)
for side in (-1.0, 1.0):
    for k in range(2):
        z0 = -30.0 - 50.0 * k
        part.prism("x", rounded_rect(-d + 12.0, d - 12.0, z0 - 36.0, z0, 3.0), *sorted((side * 11.0, side * 13.0)),
                   MAG)
part.prism("z", rounded_rect(-8.0, 8.0, -d + 2.0, d - 4.0, 2.0, per_corner=3), -4.0, 0.0, STEEL)
part.cylinder("y", 5.6, (0.0, -0.5), -d + 3.0, 20.0, BRASS)
part.prism("y", circle((0.0, -0.5), 3.4, 16), 20.0, 32.0, COPPER)
part.prism("z", rounded_rect(-13.5, 13.5, -d - 2.0, d + 3.0, 3.5, per_corner=3), -MAGAZINE_LENGTH - 6.0,
           -MAGAZINE_LENGTH, STEEL_BLUE)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP), rotation=(MAGAZINE_RAKE, 0.0, 0.0))

kit.finish(ROOT, "talon")
