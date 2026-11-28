"""Builds the Squall, the automatic shotgun: an original drum-fed combat
shotgun, a boxy gunmetal receiver with a rail along its top, a big olive
12-round drum under it, a square vented handguard over a heavy barrel and
gas tube, a fat muzzle brake, and a solid polymer stock with a cheek riser.
The Thresher's heights (rail, bore, sight line) and irons, so it aims the
same: a ghost-ring rear and a post with an orange dot between guard ears on
the gas block. A mount on the rail for the reflex and 2x.

Built for the game like the Thresher (see shotgun.py and gunkit.py):
metres, `size` (0.29 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
charging handle on the left), IronSightRear, IronSightFront, AimPoint,
MuzzlePoint, SightMount and Magazine (the drum: its origin is the top of
its neck).

Saves art/squall.blend and exports assets/models/weapons/squall.glb. Run with:
blender --background --factory-startup --python squall.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, circle, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 290.0
TRUE_LENGTH = 790.0
kit = Kit("Squall", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver; the Thresher's heights.
REAR_Y = -230.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
UPPER_TOP = 50.0
RAIL_TOP = 57.0
BORE_Z = 30.0
SIGHT_LINE_Z = 80.0
HALF_WIDTH = 18.0
RECEIVER_FRONT = 250.0
HANDGUARD_FRONT = 420.0
GAS_Y = (424.0, 460.0)
BOLT_FACE_Y = 225.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 30.0
FRONT_POST_Y = (444.0, 449.0)
SIGHT_MOUNT_Y = 110.0
APERTURE_RADIUS = 4.6
RING_RADIUS = 6.0
POST_HALF_WIDTH = 5.5
EARS_X = (15.5, 17.5)
GRIP_ANGLE = math.radians(20.0)
GRIP_TOP = (98.0, -8.0)
MAGAZINE_TOP = (186.0, JOINT_Z)
DRUM_RADIUS = 60.0
DRUM_HALF_WIDTH = 27.0
DRUM_DROP = 28.0

GUNMETAL = kit.material("Receiver", (0.045, 0.048, 0.052), roughness=0.4)
POLYMER = kit.material("Polymer", (0.03, 0.031, 0.033), roughness=0.8)
DRUM = kit.material("Drum", (0.075, 0.08, 0.035), roughness=0.75)
DRUM_DARK = kit.material("DrumDark", (0.035, 0.04, 0.018), roughness=0.8)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
HULL = kit.material("Hull", (0.5, 0.04, 0.03), roughness=0.6)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: a tall box, chamfered along the top, ribbed along its
# sides, with the port on the right, the handle's slot on the left and the
# drum's well underneath.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w, -10.0), (w, -10.0), (w, UPPER_TOP - 5.0), (w - 5.0, UPPER_TOP), (-w + 5.0, UPPER_TOP),
                 (-w, UPPER_TOP - 5.0)], 0.0, RECEIVER_FRONT, GUNMETAL)
receiver = part.to_object("Receiver")
part = Part()
handle_y = BOLT_FACE_Y - 24.0
part.box(0.0, w + 1.0, 130.0, BOLT_FACE_Y - 4.0, 20.0, 42.0, GUNMETAL)
part.box(-w - 1.0, -w + 5.0, handle_y - BOLT_TRAVEL - 4.0, handle_y + 9.0, 30.0, 37.0, GUNMETAL)
part.box(-14.6, 14.6, MAGAZINE_TOP[0] - 30.0, MAGAZINE_TOP[0] + 30.0, -12.0, JOINT_Z + 0.5, GUNMETAL)
for i in range(4):
    for side in (-1.0, 1.0):
        part.box(*sorted((side * (w - 1.0), side * (w + 1.0))), 14.0, 118.0, -2.0 + 8.0 * i, 1.0 + 8.0 * i,
                 GUNMETAL)
boolean(receiver, part.to_object("ReceiverCuts"))
part = Part()
rail(part, 4.0, RECEIVER_FRONT + 120.0, UPPER_TOP, RAIL_TOP, GUNMETAL)
part.to_object("Rail")

# The handguard: square, vented along its sides and bottom.
part = Part()
part.prism("y", rounded_rect(-20.0, 20.0, -4.0, UPPER_TOP, 4.0), RECEIVER_FRONT, HANDGUARD_FRONT, POLYMER)
handguard = part.to_object("Handguard")
part = Part()
for i in range(6):
    y0 = RECEIVER_FRONT + 14.0 + 26.0 * i
    for side in (-1.0, 1.0):
        part.prism("x", rounded_rect(y0, y0 + 16.0, 8.0, 38.0, 4.0), *sorted((side * 16.0, side * 24.0)), POLYMER)
    part.prism("z", rounded_rect(-10.0, 10.0, y0, y0 + 16.0, 4.0), -8.0, 0.0, POLYMER)
boolean(handguard, part.to_object("HandguardVents"))

# The barrel, the gas tube under it, the gas block carrying the front
# sight, and the muzzle brake.
part = Part()
part.tube(12.5, 9.2, BOLT_FACE_Y, 520.0, 30.0, BORE_Z, STEEL, segments=22)
part.cylinder("y", 6.0, (0.0, BORE_Z - 19.0), RECEIVER_FRONT, GAS_Y[1], STEEL, segments=14)
part.to_object("Barrel")
part = Part()
part.box(-13.0, 13.0, *GAS_Y, BORE_Z - 27.0, UPPER_TOP, GUNMETAL)
rail(part, GAS_Y[0], GAS_Y[1], UPPER_TOP, RAIL_TOP, GUNMETAL)
part.to_object("GasBlock")
part = Part()
part.prism("y", rounded_rect(-17.0, 17.0, BORE_Z - 15.0, BORE_Z + 15.0, 6.0), 512.0, MUZZLE_Y, STEEL)
brake = part.to_object("MuzzleBrake")
part = Part()
for i in range(3):
    y0 = 520.0 + 12.0 * i
    part.box(-19.0, 19.0, y0, y0 + 7.0, BORE_Z - 9.0, BORE_Z + 9.0, STEEL)
part.cylinder("y", 9.5, (0.0, BORE_Z), 516.0, MUZZLE_Y + 1.0, STEEL, segments=20)
boolean(brake, part.to_object("BrakePorts"))

# The stock: solid polymer, its comb level under the sight line, a cheek
# riser on it and a rubber butt pad.
STOCK_BACK = REAR_Y + 12.0
part = Part()
part.prism("x", rounded_polygon([(2.0, -10.0), (2.0, 44.0), (STOCK_BACK, 40.0), (STOCK_BACK, -62.0),
                                 (-90.0, -36.0), (-60.0, -16.0)], 8.0), -15.0, 15.0, POLYMER)
stock = part.to_object("Stock")
part = Part()
part.prism("x", rounded_polygon([(-70.0, -8.0), (-70.0, 24.0), (-170.0, 22.0), (-170.0, -36.0), (-110.0, -22.0)],
                                10.0), -20.0, 20.0, POLYMER)
boolean(stock, part.to_object("StockHole"))
part = Part()
part.prism("y", rounded_rect(-10.0, 10.0, 40.0, 46.0, 2.5, per_corner=3), -170.0, -60.0, RUBBER)
part.prism("y", rounded_rect(-16.5, 16.5, -64.0, 42.0, 5.0), REAR_Y, STOCK_BACK, RUBBER)
part.to_object("StockPads")

# The bolt, showing through the port, and the charging handle on the left.
part = Part()
part.box(-10.0, 10.0, BOLT_FACE_Y - BOLT_TRAVEL - 6.0, BOLT_FACE_Y, 18.0, 42.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(-w - 1.5, -10.0, handle_y, handle_y + 6.0, 31.0, 36.0, STEEL)
part.prism("z", rounded_rect(-w - 13.0, -w - 1.5, handle_y - 4.0, handle_y + 10.0, 3.0, per_corner=3), 29.0, 38.0,
           GUNMETAL)
part.to_object("ChargingHandle", origin=(-w, handle_y + 3.0, 33.5), parent=bolt)

# The grip, the trigger guard and the trigger.
part = Part()
sections = [(6.0, -17.0, 16.0, 13.0, 3.0), (-6.0, -18.0, 17.0, 13.5, 6.0), (-45.0, -18.5, 16.5, 14.0, 7.5),
            (-88.0, -17.5, 16.0, 13.5, 7.5), (-98.0, -19.0, 18.0, 15.0, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], POLYMER)
part.band([(152.0, -10.0), (150.0, -32.0), (140.0, -40.0), (122.0, -42.0), (112.0, -32.0)], 5.0, -6.5, 6.5,
          POLYMER)
part.to_object("Grip")
part = Part()
part.band([(128.0, -11.0), (127.3, -17.0), (128.1, -23.0), (130.0, -28.0), (132.8, -31.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 128.0, -11.0))

# The irons: the rear on the receiver's rail, the front on the gas block's.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, GUNMETAL)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, GUNMETAL, FRONT_DOT)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The drum: a neck up into the well with the top shell in its lips, and a
# fat round drum under it with a winding key and ribs on each face.
part = Part()
part.prism("z", rounded_rect(-14.0, 14.0, -29.0, 29.0, 3.0, per_corner=3), -DRUM_DROP - 6.0, -2.0, DRUM_DARK)
part.cylinder("y", 9.5, (0.0, -1.0), -22.0, 26.0, HULL, segments=14)
centre = (0.0, -DRUM_DROP - DRUM_RADIUS + 6.0)
part.cylinder("x", DRUM_RADIUS, centre, -DRUM_HALF_WIDTH, DRUM_HALF_WIDTH, DRUM, segments=36)
for side in (-1.0, 1.0):
    face = side * DRUM_HALF_WIDTH
    part.cylinder("x", DRUM_RADIUS - 8.0, centre, *sorted((face, face + side * 2.5)), DRUM_DARK,
                  segments=32)
    part.cylinder("x", 12.0, centre, *sorted((face, face + side * 6.0)), DRUM_DARK, segments=18)
    part.box(*sorted((face + side * 5.0, face + side * 9.0)), -3.0, 3.0, centre[1] - 16.0, centre[1] + 16.0, STEEL)
for k in range(12):
    angle = k * math.tau / 12
    y, z = (DRUM_RADIUS + 0.5) * math.cos(angle), centre[1] + (DRUM_RADIUS + 0.5) * math.sin(angle)
    part.prism("x", circle((y, z), 2.4, 8), -DRUM_HALF_WIDTH + 3.0, DRUM_HALF_WIDTH - 3.0, DRUM_DARK)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP))

kit.finish(ROOT, "squall")
