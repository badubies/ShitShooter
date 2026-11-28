"""Builds the Mantis, the light sniper: an original lightweight bolt action,
a black round receiver bedded in a one-piece coyote sporter stock with a
slim fore-end and a pistol grip, a slim stainless barrel with a front
sight on a ramp at its end, a flush six-round magazine, and a short rail
on the receiver. The Longbow's heights (bore, rail, sight line), bolt and
irons, so it aims and works the same. The rail takes the reflex, 2x, 3x
and scope.

Built for the game like the Longbow (see sniper.py and gunkit.py): metres,
`size` (0.4 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs):
- Bolt: its origin is on the bore; turned about it to lift the handle on
  the right, drawn back, pushed home and turned down to lock (src/player.rs).
  Its handle (BoltHandle) is its child.
- IronSightRear, IronSightFront, AimPoint, MuzzlePoint, SightMount, Magazine.

Saves art/mantis.blend and exports assets/models/weapons/mantis.glb. Run with:
blender --background --factory-startup --python mantis.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, circle, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 400.0
TRUE_LENGTH = 1060.0
kit = Kit("Mantis", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver; the Longbow's heights.
REAR_Y = -330.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
BORE_Z = 0.0
RECEIVER_RADIUS = 16.0
RECEIVER_FRONT = 205.0
RAIL_BOTTOM = 15.0
RAIL_TOP = 26.0
SIGHT_LINE_Z = RAIL_TOP + 26.0
BOLT_FACE_Y = 196.0
HANDLE_Y = 16.0
HANDLE_DOWN = math.radians(35.0)
REAR_SIGHT_Y = 150.0
FRONT_SIGHT_Y = 670.0
FRONT_POST_Y = (FRONT_SIGHT_Y + 9.0, FRONT_SIGHT_Y + 14.0)
APERTURE_RADIUS = 4.6
RING_RADIUS = 6.0
POST_HALF_WIDTH = 4.7
EARS_X = (14.5, 16.5)
SIGHT_MOUNT_Y = 150.0
MAGAZINE_TOP = (128.0, -26.0)
MAGAZINE_LENGTH = 22.0
MAGAZINE_HALF_DEPTH = 36.0

RECEIVER = kit.material("Receiver", (0.028, 0.030, 0.033), roughness=0.38)
BOLT = kit.material("Bolt", (0.16, 0.165, 0.17), roughness=0.25)
STAINLESS = kit.material("Barrel", (0.3, 0.3, 0.29), roughness=0.3)
COYOTE = kit.material("Stock", (0.2, 0.13, 0.065), roughness=0.75)
COYOTE_DARK = kit.material("StockDark", (0.1, 0.065, 0.032), roughness=0.85)
MAG = kit.material("Magazine", (0.04, 0.041, 0.044), roughness=0.7)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)

# The receiver: a round tube, the ejection port on the right, and the notch
# at its back on the right that the handle turns down into.
part = Part()
part.cylinder("y", RECEIVER_RADIUS, (0.0, BORE_Z), 0.0, RECEIVER_FRONT, RECEIVER, segments=32)
receiver = part.to_object("Receiver")
part = Part()
part.cylinder("y", 10.0, (0.0, BORE_Z), -1.0, RECEIVER_FRONT - 12.0, RECEIVER, segments=24)
part.box(0.0, RECEIVER_RADIUS + 2.0, 62.0, 150.0, -2.0, 12.0, RECEIVER)
sector = [(0.0, BORE_Z)] + [(30.0 * math.cos(math.radians(a)), BORE_Z + 30.0 * math.sin(math.radians(a)))
                            for a in range(-52, 47, 6)]
part.prism("y", sector, -1.0, HANDLE_Y + 9.0, RECEIVER)
boolean(receiver, part.to_object("ReceiverCuts"))
part = Part()
part.box(-7.0, 7.0, -2.0, RECEIVER_FRONT - 2.0, RECEIVER_RADIUS - 4.0, RAIL_TOP - 1.0, RECEIVER)
rail(part, -2.0, RECEIVER_FRONT - 2.0, RAIL_TOP - 7.0, RAIL_TOP, RECEIVER)
part.to_object("Rail")

# The barrel: slim, tapering, stainless; a ramp near its end for the front
# sight, and a thread cap on the muzzle.
part = Part()
part.loft([[(x, y, z) for x, z in circle((0.0, BORE_Z), r, 24)]
           for y, r in ((RECEIVER_FRONT - 4.0, 13.0), (280.0, 11.0), (MUZZLE_Y - 14.0, 8.0))], STAINLESS)
part.to_object("Barrel")
part = Part()
part.tube(9.0, 3.2, MUZZLE_Y - 16.0, MUZZLE_Y, 12.0, BORE_Z, RECEIVER, segments=20)
part.prism("x", [(FRONT_SIGHT_Y - 26.0, 6.0), (FRONT_SIGHT_Y + 24.0, 6.0), (FRONT_SIGHT_Y + 24.0, RAIL_TOP),
                 (FRONT_SIGHT_Y - 4.0, RAIL_TOP)], -6.0, 6.0, RECEIVER)
part.to_object("MuzzleCap")

# The stock: one piece, from the butt to the fore-end's tip, the receiver
# bedded on it; a pistol grip at the wrist, a straight comb under the eye,
# the magazine's well in its floor, a notch on the right for the handle,
# grip panels and a rubber butt pad.
STOCK_BACK = REAR_Y + 18.0
FOREND_TIP = 470.0
outline = [(FOREND_TIP, -6.0), (FOREND_TIP - 10.0, -30.0), (200.0, -34.0), (180.0, -44.0), (70.0, -44.0),
           (60.0, -32.0), (40.0, -32.0), (24.0, -48.0), (-4.0, -110.0), (-34.0, -112.0), (-40.0, -70.0),
           (-70.0, -56.0), (STOCK_BACK, -108.0), (STOCK_BACK, -12.0), (-60.0, -12.0), (-8.0, -2.0),
           (RECEIVER_FRONT, -6.0)]
part = Part()
part.prism("x", rounded_polygon(outline, 6.0, per_corner=3), -16.0, 16.0, COYOTE)
stock = part.to_object("Stock")
part = Part()
part.box(-12.8, 12.8, MAGAZINE_TOP[0] - MAGAZINE_HALF_DEPTH - 1.0, MAGAZINE_TOP[0] + MAGAZINE_HALF_DEPTH + 1.0,
         -50.0, -16.0, COYOTE)
part.box(9.0, 20.0, HANDLE_Y - 13.0, HANDLE_Y + 12.0, -24.0, 0.0, COYOTE)
part.cylinder("y", RECEIVER_RADIUS + 0.5, (0.0, BORE_Z), -1.0, RECEIVER_FRONT + 1.0, COYOTE, segments=32)
part.cylinder("y", 13.5, (0.0, BORE_Z), RECEIVER_FRONT, FOREND_TIP + 1.0, COYOTE, segments=24)
boolean(stock, part.to_object("StockCuts"))
part = Part()
for side in (-1.0, 1.0):
    part.prism("x", rounded_polygon([(16.0, -52.0), (-2.0, -104.0), (-26.0, -104.0), (-30.0, -72.0), (-8.0, -50.0)],
                                    5.0), *sorted((side * 15.5, side * 16.6)), COYOTE_DARK)
    part.prism("x", rounded_polygon([(380.0, -10.0), (440.0, -10.0), (436.0, -26.0), (384.0, -28.0)], 5.0),
               *sorted((side * 15.5, side * 16.6)), COYOTE_DARK)
part.prism("y", rounded_rect(-17.0, 17.0, -110.0, -10.0, 6.0), REAR_Y, STOCK_BACK, RUBBER)
for y, z in ((-260.0, -100.0), (430.0, -28.0)):
    part.ring("x", (y, z - 6.0), 3.0, 5.5, -1.5, 1.5, STEEL, segments=14)
part.to_object("StockDetails")

# The trigger guard and trigger.
part = Part()
part.band([(63.0, -34.0), (58.0, -62.0), (50.0, -68.0), (30.0, -68.0), (16.0, -58.0)], 4.5, -6.0, 6.0, RECEIVER)
part.to_object("TriggerGuard")
part = Part()
part.band([(44.0, -42.0), (43.3, -48.0), (44.1, -54.0), (46.0, -58.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 44.0, -42.0))

# The bolt: its body inside the receiver, the shroud at its back, and the
# handle, built straight out to the right and turned down: the Longbow's.
part = Part()
part.cylinder("y", 9.5, (0.0, BORE_Z), -2.0, BOLT_FACE_Y, BOLT, segments=24)
part.box(9.0, 10.2, BOLT_FACE_Y - 14.0, BOLT_FACE_Y - 1.0, BORE_Z - 2.5, BORE_Z + 2.5, BOLT)
part.loft([[(x, y, z) for x, z in circle((0.0, BORE_Z), r, 24)]
           for y, r in ((-1.0, 11.0), (-6.0, 12.0), (-28.0, 12.0), (-34.0, 10.0), (-37.0, 7.5))], RECEIVER)
part.cylinder("y", 3.0, (0.0, BORE_Z), -37.6, -36.0, FRONT_DOT, segments=12)
bolt = part.to_object("Bolt", origin=(0.0, 0.0, BORE_Z))
part = Part()
part.cylinder("y", 10.4, (0.0, BORE_Z), HANDLE_Y - 7.0, HANDLE_Y + 7.0, BOLT, segments=24)
sweep = lambda x: HANDLE_Y - 0.25 * max(x - 8.0, 0.0)
part.loft([[(x, sweep(x) + r * math.cos(t), BORE_Z + r * math.sin(t)) for t in (i * math.tau / 14 for i in range(14))]
           for x, r in ((6.0, 4.2), (24.0, 3.6), (40.0, 3.4))], BOLT)
knob_y = sweep(40.0)
part.loft([[(x, knob_y + r * math.cos(t), BORE_Z + r * math.sin(t)) for t in (i * math.tau / 20 for i in range(20))]
           for x, r in ((38.0, 3.6), (40.0, 6.5), (44.0, 8.0), (50.0, 8.0), (53.0, 6.0), (54.5, 3.5))], BOLT)
part.to_object("BoltHandle", origin=(0.0, HANDLE_Y, BORE_Z), parent=bolt, rotation=(0.0, HANDLE_DOWN, 0.0))

# The irons: the rear on the receiver's rail, the front on the barrel's ramp.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, RECEIVER)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, RECEIVER, FRONT_DOT)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The magazine: a short steel box all but flush with the stock's floor.
d = MAGAZINE_HALF_DEPTH
part = Part()
part.prism("z", rounded_rect(-12.0, 12.0, -d, d, 3.0, per_corner=3), -MAGAZINE_LENGTH, 6.0, MAG)
part.cylinder("y", 5.0, (0.0, 4.0), -d + 4.0, d - 4.0, BRASS)
part.prism("z", rounded_rect(-13.0, 13.0, -d - 1.5, d + 1.5, 3.5, per_corner=3), -MAGAZINE_LENGTH - 4.0,
           -MAGAZINE_LENGTH, RECEIVER)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP))

kit.finish(ROOT, "mantis")
