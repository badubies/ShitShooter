"""Builds the Torrent, the light machine gun: an original drum-fed LMG, a
light grey receiver and fixed stock, a long heavy barrel with a carry
handle and a gas block carrying the front sight, a short vented handguard
with a folded bipod under it, and a black twin drum of 75 rounds under the
receiver, one drum either side of the feed tower. The Anvil's heights
(rail, bore, sight line) and irons, so it aims the same: forward on the
rail. A mount on the rail for the reflex, 2x and 3x.

Built for the game like the Anvil (see lmg.py and gunkit.py): metres,
`size` (0.37 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
charging handle on the left), IronSightRear, IronSightFront, AimPoint,
MuzzlePoint, SightMount and Magazine (the twin drum: its origin is the top
of its tower).

Saves art/torrent.blend and exports assets/models/weapons/torrent.glb. Run with:
blender --background --factory-startup --python torrent.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, circle, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 370.0
TRUE_LENGTH = 1000.0
kit = Kit("Torrent", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver; the Anvil's heights.
REAR_Y = -250.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
UPPER_TOP = 60.0
RAIL_TOP = 67.0
BORE_Z = 32.0
SIGHT_LINE_Z = RAIL_TOP + 23.0
HALF_WIDTH = 19.0
RECEIVER_FRONT = 260.0
HANDGUARD_FRONT = 400.0
GAS_Y = (470.0, 506.0)
BOLT_FACE_Y = 236.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 190.0
FRONT_SIGHT_Y = 478.0
FRONT_POST_Y = (FRONT_SIGHT_Y + 9.0, FRONT_SIGHT_Y + 14.0)
APERTURE_RADIUS = 4.4
RING_RADIUS = 5.8
POST_HALF_WIDTH = 3.9
EARS_X = (12.5, 14.5)
SIGHT_MOUNT_Y = 185.0
GRIP_ANGLE = math.radians(20.0)
GRIP_TOP = (84.0, -8.0)
MAGAZINE_TOP = (186.0, JOINT_Z)
DRUM_RADIUS = 52.0
DRUM_WIDTH = 34.0
TOWER_DROP = 46.0

GREY = kit.material("Body", (0.12, 0.125, 0.13), roughness=0.6)
RECEIVER = kit.material("Receiver", (0.028, 0.030, 0.033), roughness=0.4)
DRUM = kit.material("Drum", (0.03, 0.031, 0.033), roughness=0.7)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: a tall grey box, chamfered along its top, the port on the
# right, the handle's slot on the left, the drum's well under it.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w, -8.0), (w, -8.0), (w, UPPER_TOP - 5.0), (w - 5.0, UPPER_TOP), (-w + 5.0, UPPER_TOP),
                 (-w, UPPER_TOP - 5.0)], 0.0, RECEIVER_FRONT, GREY)
receiver = part.to_object("Receiver")
part = Part()
handle_y = BOLT_FACE_Y - 30.0
part.box(0.0, w + 1.0, 140.0, BOLT_FACE_Y - 4.0, 22.0, 44.0, GREY)
part.box(-w - 1.0, -w + 5.0, handle_y - BOLT_TRAVEL - 4.0, handle_y + 9.0, 34.0, 41.0, GREY)
part.box(-16.6, 16.6, MAGAZINE_TOP[0] - 26.0, MAGAZINE_TOP[0] + 26.0, -10.0, JOINT_Z + 0.5, GREY)
boolean(receiver, part.to_object("ReceiverCuts"))
part = Part()
rail(part, 4.0, RECEIVER_FRONT - 4.0, UPPER_TOP, RAIL_TOP, RECEIVER)
part.to_object("Rail")

# The handguard, vented, with the bipod folded under it; the barrel, heavy,
# with the carry handle on its clamp and the gas block carrying the front
# sight's short rail; and a slotted flash hider.
part = Part()
part.prism("y", rounded_rect(-20.0, 20.0, 6.0, 52.0, 5.0), RECEIVER_FRONT, HANDGUARD_FRONT, GREY)
handguard = part.to_object("Handguard")
part = Part()
for i in range(4):
    y0 = RECEIVER_FRONT + 14.0 + 32.0 * i
    for side in (-1.0, 1.0):
        part.prism("x", rounded_rect(y0, y0 + 20.0, 18.0, 42.0, 5.0), *sorted((side * 16.0, side * 24.0)), GREY)
boolean(handguard, part.to_object("HandguardVents"))
part = Part()
part.tube(12.0, 3.0, BOLT_FACE_Y, 700.0, 20.0, BORE_Z, STEEL, segments=22)
part.to_object("Barrel")
part = Part()
part.cylinder("y", 16.0, (0.0, BORE_Z), 410.0, 440.0, RECEIVER, segments=22)
part.band([(414.0, BORE_Z + 14.0), (414.0, UPPER_TOP + 14.0), (424.0, UPPER_TOP + 22.0), (448.0, UPPER_TOP + 22.0)],
          6.0, -4.0, 4.0, RECEIVER)
part.box(-4.0, 4.0, 330.0, 452.0, UPPER_TOP + 19.0, UPPER_TOP + 25.0, RECEIVER)
part.band([(334.0, UPPER_TOP + 22.0), (330.0, UPPER_TOP + 8.0), (330.0, 56.0)], 6.0, -4.0, 4.0, RECEIVER)
part.to_object("CarryHandle")
part = Part()
part.box(-12.0, 12.0, *GAS_Y, BORE_Z - 10.0, RAIL_TOP - 7.0, RECEIVER)
rail(part, GAS_Y[0], GAS_Y[1], RAIL_TOP - 7.0, RAIL_TOP, RECEIVER, half=8.0)
part.to_object("GasBlock")
part = Part()
part.tube(13.0, 4.5, 690.0, MUZZLE_Y, 40.0, BORE_Z, STEEL, segments=22)
hider = part.to_object("FlashHider")
part = Part()
# A slot right through, up and down and side to side.
part.box(-2.0, 2.0, 712.0, MUZZLE_Y + 1.0, BORE_Z - 15.0, BORE_Z + 15.0, STEEL)
part.box(-15.0, 15.0, 712.0, MUZZLE_Y + 1.0, BORE_Z - 2.0, BORE_Z + 2.0, STEEL)
boolean(hider, part.to_object("FlashHiderSlots"))
part = Part()
part.box(-11.0, 11.0, HANDGUARD_FRONT - 26.0, HANDGUARD_FRONT - 6.0, -4.0, 8.0, RECEIVER)
for side in (-1.0, 1.0):
    part.cylinder("y", 4.0, (side * 8.0, -6.0), RECEIVER_FRONT + 30.0, HANDGUARD_FRONT - 16.0, STEEL, segments=10)
    part.prism("y", rounded_rect(side * 8.0 - 6.0, side * 8.0 + 6.0, -12.0, -2.0, 3.0), RECEIVER_FRONT + 18.0,
               RECEIVER_FRONT + 32.0, RUBBER)
part.to_object("Bipod")

# The stock: fixed polymer, a straight comb under the sight line, a sling
# slot through its toe, a rubber butt pad.
STOCK_BACK = REAR_Y + 12.0
part = Part()
part.prism("x", rounded_polygon([(2.0, -8.0), (2.0, 54.0), (STOCK_BACK, 50.0), (STOCK_BACK, -62.0),
                                 (-100.0, -34.0), (-40.0, -14.0)], 7.0), -15.0, 15.0, GREY)
stock = part.to_object("Stock")
part = Part()
part.prism("x", rounded_polygon([(-180.0, -50.0), (-180.0, -40.0), (-212.0, -46.0), (-212.0, -56.0)], 3.0),
           -20.0, 20.0, GREY)
boolean(stock, part.to_object("StockSlot"))
part = Part()
part.prism("y", rounded_rect(-16.5, 16.5, -64.0, 52.0, 5.0), REAR_Y, STOCK_BACK, RUBBER)
part.prism("y", rounded_rect(-10.0, 10.0, 50.0, 56.0, 2.5, per_corner=3), -180.0, -40.0, RUBBER)
part.to_object("StockPads")

# The bolt and the charging handle on the left.
part = Part()
part.box(-9.0, 9.0, BOLT_FACE_Y - BOLT_TRAVEL, BOLT_FACE_Y, 23.0, 43.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(-w - 1.5, -9.0, handle_y, handle_y + 6.0, 35.0, 40.0, STEEL)
part.prism("z", rounded_rect(-w - 13.0, -w - 1.5, handle_y - 4.0, handle_y + 10.0, 3.0, per_corner=3), 33.0, 42.0,
           RECEIVER)
part.to_object("ChargingHandle", origin=(-w, handle_y + 3.0, 37.5), parent=bolt)

# The grip, the trigger guard and the trigger.
part = Part()
sections = [(6.0, -17.0, 16.0, 13.0, 3.0), (-6.0, -18.0, 17.0, 13.5, 6.0), (-45.0, -18.5, 16.5, 14.0, 7.5),
            (-88.0, -17.5, 16.0, 13.5, 7.5), (-98.0, -19.0, 18.0, 15.0, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], RECEIVER)
part.band([(136.0, -8.0), (134.0, -30.0), (124.0, -38.0), (106.0, -40.0), (96.0, -30.0)], 5.0, -6.0, 6.0, GREY)
part.to_object("Grip")
part = Part()
part.band([(112.0, -9.0), (111.3, -15.0), (112.1, -21.0), (114.0, -26.0), (116.8, -29.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 112.0, -9.0))

# The irons: the rear on the receiver's rail, the front on the gas block's.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, RECEIVER)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, RECEIVER, FRONT_DOT, dot_radius=1.9)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The twin drum: a tower up into the well with a round in its lips, and a
# drum either side of the tower's foot, each with a cap on its outer face.
part = Part()
part.prism("z", rounded_rect(-14.0, 14.0, -24.0, 24.0, 3.0, per_corner=3), -TOWER_DROP - DRUM_RADIUS, -2.0, DRUM)
part.cylinder("y", 4.8, (0.0, -1.0), -20.0, 16.0, BRASS)
centre_z = -TOWER_DROP - DRUM_RADIUS + 14.0
for side in (-1.0, 1.0):
    near, far = side * 13.0, side * (13.0 + DRUM_WIDTH)
    part.cylinder("x", DRUM_RADIUS, (0.0, centre_z), *sorted((near, far)), DRUM, segments=32)
    part.cylinder("x", DRUM_RADIUS - 10.0, (0.0, centre_z), *sorted((far, far + side * 3.0)), RECEIVER, segments=28)
    part.cylinder("x", 10.0, (0.0, centre_z), *sorted((far, far + side * 7.0)), STEEL, segments=16)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP))

kit.finish(ROOT, "torrent")
