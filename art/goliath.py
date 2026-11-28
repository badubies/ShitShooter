"""Builds the Goliath, the anti-materiel rifle: an original bolt action for a
huge cartridge, a slab-sided receiver with a long rail along its top, a
heavy barrel in a round vented shroud, a big two-chamber muzzle brake, a
folded bipod at the shroud's front, a fat four-round magazine, and a
skeleton stock with a cheek riser, a monopod and a thick recoil pad. The
Longbow's heights (bore, rail, sight line), bolt and irons, so it aims and
works the same. The rail takes the reflex, 2x, 3x and scope.

Built for the game like the Longbow (see sniper.py and gunkit.py): metres,
`size` (0.48 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs):
- Bolt: its origin is on the bore; turned about it to lift the handle on
  the right, drawn back, pushed home and turned down to lock (src/player.rs).
  Its handle (BoltHandle) is its child.
- IronSightRear, IronSightFront, AimPoint, MuzzlePoint, SightMount, Magazine.

Saves art/goliath.blend and exports assets/models/weapons/goliath.glb. Run with:
blender --background --factory-startup --python goliath.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, circle, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 480.0
TRUE_LENGTH = 1450.0
kit = Kit("Goliath", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver; the Longbow's heights.
REAR_Y = -360.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
BORE_Z = 0.0
HALF_WIDTH = 24.0
RECEIVER_TOP = 15.0
RECEIVER_BOTTOM = -40.0
RECEIVER_FRONT = 300.0
SHROUD = (RECEIVER_FRONT, 760.0)
SHROUD_RADIUS = 26.0
BRAKE = (950.0, MUZZLE_Y)
RAIL_TOP = 26.0
SIGHT_LINE_Z = RAIL_TOP + 26.0
BOLT_FACE_Y = 270.0
HANDLE_Y = 22.0
HANDLE_DOWN = math.radians(35.0)
REAR_SIGHT_Y = 200.0
FRONT_SIGHT_Y = 720.0
FRONT_POST_Y = (FRONT_SIGHT_Y + 9.0, FRONT_SIGHT_Y + 14.0)
APERTURE_RADIUS = 4.6
RING_RADIUS = 6.0
POST_HALF_WIDTH = 4.7
EARS_X = (14.5, 16.5)
SIGHT_MOUNT_Y = 210.0
GRIP_ANGLE = math.radians(18.0)
GRIP_TOP = (40.0, RECEIVER_BOTTOM)
MAGAZINE_TOP = (176.0, RECEIVER_BOTTOM + 14.0)
MAGAZINE_LENGTH = 86.0
MAGAZINE_HALF_DEPTH = 52.0

RECEIVER = kit.material("Receiver", (0.035, 0.037, 0.04), roughness=0.45)
DARK = kit.material("Dark", (0.02, 0.021, 0.023), roughness=0.6)
BOLT = kit.material("Bolt", (0.16, 0.165, 0.17), roughness=0.25)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
MAG = kit.material("Magazine", (0.04, 0.041, 0.044), roughness=0.6)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: a slab, chamfered along its top, ribbed along its sides,
# the bolt's channel through it, the port on the right, the handle's notch
# at its back on the right, the magazine's well in its floor.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w, RECEIVER_BOTTOM), (w, RECEIVER_BOTTOM), (w, RECEIVER_TOP - 6.0), (w - 6.0, RECEIVER_TOP),
                 (-w + 6.0, RECEIVER_TOP), (-w, RECEIVER_TOP - 6.0)], 0.0, RECEIVER_FRONT, RECEIVER)
receiver = part.to_object("Receiver")
part = Part()
part.cylinder("y", 12.0, (0.0, BORE_Z), -1.0, RECEIVER_FRONT - 14.0, RECEIVER, segments=24)
part.box(0.0, w + 2.0, 80.0, 190.0, -6.0, 10.0, RECEIVER)
sector = [(0.0, BORE_Z)] + [(36.0 * math.cos(math.radians(a)), BORE_Z + 36.0 * math.sin(math.radians(a)))
                            for a in range(-52, 47, 6)]
part.prism("y", sector, -1.0, HANDLE_Y + 11.0, RECEIVER)
part.box(-15.6, 15.6, MAGAZINE_TOP[0] - MAGAZINE_HALF_DEPTH - 1.0, MAGAZINE_TOP[0] + MAGAZINE_HALF_DEPTH + 1.0,
         RECEIVER_BOTTOM - 2.0, RECEIVER_BOTTOM + 16.0, RECEIVER)
for i in range(3):
    for side in (-1.0, 1.0):
        part.box(*sorted((side * (w - 1.2), side * (w + 1.0))), 210.0, 290.0, -34.0 + 9.0 * i, -29.0 + 9.0 * i,
                 RECEIVER)
boolean(receiver, part.to_object("ReceiverCuts"))
part = Part()
part.box(-7.0, 7.0, -2.0, SHROUD[1] - 2.0, RECEIVER_TOP - 1.0, RAIL_TOP - 1.0, RECEIVER)
rail(part, -2.0, SHROUD[1] - 2.0, RAIL_TOP - 7.0, RAIL_TOP, RECEIVER, half=10.0)
part.to_object("Rail")

# The barrel shroud, vented, round the heavy barrel; the barrel out of it
# and the big two-chamber brake on its end.
part = Part()
part.cylinder("y", SHROUD_RADIUS, (0.0, BORE_Z), *SHROUD, RECEIVER, segments=30)
shroud = part.to_object("Shroud")
part = Part()
for i in range(7):
    y0 = SHROUD[0] + 30.0 + 60.0 * i
    for side in (-1.0, 1.0):
        part.prism("x", rounded_rect(y0, y0 + 40.0, -8.0, 8.0, 7.0), *sorted((side * 16.0, side * 30.0)), RECEIVER)
boolean(shroud, part.to_object("ShroudVents"))
part = Part()
part.cylinder("y", 17.0, (0.0, BORE_Z), SHROUD[0] - 10.0, BRAKE[0] + 6.0, STEEL, segments=24)
part.to_object("Barrel")
part = Part()
part.prism("y", rounded_rect(-34.0, 34.0, -18.0, 18.0, 6.0), *BRAKE, DARK)
brake = part.to_object("MuzzleBrake")
part = Part()
for y0 in (BRAKE[0] + 16.0, BRAKE[0] + 62.0):
    part.box(-36.0, 36.0, y0, y0 + 34.0, -12.0, 12.0, DARK)
part.cylinder("y", 7.5, (0.0, BORE_Z), BRAKE[0] - 1.0, BRAKE[1] + 1.0, DARK, segments=16)
boolean(brake, part.to_object("BrakeChambers"))

# The bipod, folded along the shroud, and the carry handle's base on top.
part = Part()
part.cylinder("y", SHROUD_RADIUS + 3.0, (0.0, BORE_Z), SHROUD[1] - 40.0, SHROUD[1] - 20.0, DARK, segments=30)
for side in (-1.0, 1.0):
    part.cylinder("y", 5.5, (side * 18.0, -30.0), SHROUD[0] + 80.0, SHROUD[1] - 30.0, STEEL, segments=12)
    part.prism("y", rounded_rect(side * 18.0 - 9.0, side * 18.0 + 9.0, -38.0, -24.0, 4.0), SHROUD[0] + 60.0,
               SHROUD[0] + 80.0, RUBBER)
part.to_object("Bipod")

# The stock: a skeleton frame from the back of the receiver, a cheek riser
# on posts along its top, a monopod under the butt, a thick recoil pad.
STOCK_BACK = REAR_Y + 30.0
part = Part()
part.prism("x", rounded_polygon([(0.0, RECEIVER_BOTTOM), (0.0, 8.0), (STOCK_BACK, 6.0), (STOCK_BACK, -110.0),
                                 (-170.0, -90.0), (-60.0, RECEIVER_BOTTOM - 10.0)], 8.0), -14.0, 14.0, DARK)
stock = part.to_object("Stock")
part = Part()
part.prism("x", rounded_polygon([(-50.0, -28.0), (-50.0, -6.0), (-280.0, -8.0), (-280.0, -84.0), (-170.0, -72.0)],
                                10.0), -20.0, 20.0, DARK)
boolean(stock, part.to_object("StockHole"))
part = Part()
part.prism("y", rounded_rect(-12.0, 12.0, 14.0, 24.0, 4.0), -300.0, -70.0, RECEIVER)
for y in (-280.0, -90.0):
    part.cylinder("z", 4.0, (0.0, y), 4.0, 15.0, STEEL, segments=10)
part.cylinder("z", 7.0, (0.0, -300.0), -136.0, -100.0, STEEL, segments=14)
part.cylinder("z", 11.0, (0.0, -300.0), -144.0, -136.0, RUBBER, segments=16)
part.prism("y", rounded_rect(-20.0, 20.0, -116.0, 12.0, 8.0), REAR_Y, STOCK_BACK, RUBBER)
part.to_object("StockFittings")

# The grip, the trigger guard and the trigger.
part = Part()
sections = [(8.0, -17.0, 17.0, 13.0, 3.0), (-6.0, -18.0, 18.0, 13.5, 6.0), (-45.0, -18.5, 17.5, 14.0, 7.5),
            (-86.0, -17.5, 17.0, 13.5, 7.5), (-96.0, -19.0, 19.0, 15.0, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], DARK)
part.band([(110.0, RECEIVER_BOTTOM + 5.0), (108.0, -70.0), (98.0, -78.0), (74.0, -80.0), (46.0, -68.0)], 5.0,
          -6.5, 6.5, RECEIVER)
part.to_object("Grip")
part = Part()
part.band([(84.0, -41.0), (83.3, -47.0), (84.1, -53.0), (86.0, -58.0), (88.8, -61.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 84.0, -41.0))

# The bolt: a big body in the receiver, the shroud at its back, and the
# handle, built straight out to the right and turned down.
part = Part()
part.cylinder("y", 11.5, (0.0, BORE_Z), -2.0, BOLT_FACE_Y, BOLT, segments=24)
part.box(11.0, 12.2, BOLT_FACE_Y - 16.0, BOLT_FACE_Y - 1.0, BORE_Z - 3.0, BORE_Z + 3.0, BOLT)
part.loft([[(x, y, z) for x, z in circle((0.0, BORE_Z), r, 24)]
           for y, r in ((-1.0, 14.0), (-6.0, 16.0), (-40.0, 16.0), (-48.0, 13.0), (-52.0, 9.0))], RECEIVER)
part.cylinder("y", 3.5, (0.0, BORE_Z), -52.6, -51.0, FRONT_DOT, segments=12)
bolt = part.to_object("Bolt", origin=(0.0, 0.0, BORE_Z))
part = Part()
part.cylinder("y", 12.5, (0.0, BORE_Z), HANDLE_Y - 9.0, HANDLE_Y + 9.0, BOLT, segments=24)
sweep = lambda x: HANDLE_Y - 0.2 * max(x - 10.0, 0.0)
part.loft([[(x, sweep(x) + r * math.cos(t), BORE_Z + r * math.sin(t)) for t in (i * math.tau / 14 for i in range(14))]
           for x, r in ((8.0, 6.0), (30.0, 5.2), (50.0, 5.0))], BOLT)
knob_y = sweep(50.0)
part.loft([[(x, knob_y + r * math.cos(t), BORE_Z + r * math.sin(t)) for t in (i * math.tau / 20 for i in range(20))]
           for x, r in ((48.0, 5.0), (50.0, 10.0), (54.0, 12.0), (68.0, 12.0), (71.0, 10.0), (73.0, 5.5))], RUBBER)
part.to_object("BoltHandle", origin=(0.0, HANDLE_Y, BORE_Z), parent=bolt, rotation=(0.0, HANDLE_DOWN, 0.0))

# The irons on the rail.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, RECEIVER)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, RECEIVER, FRONT_DOT)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The magazine: a fat steel box for four huge rounds, the top one showing.
d = MAGAZINE_HALF_DEPTH
part = Part()
part.prism("z", rounded_rect(-15.0, 15.0, -d, d, 4.0, per_corner=3), -MAGAZINE_LENGTH, 0.0, MAG)
part.cylinder("y", 10.0, (0.0, 4.0), -d + 4.0, d - 6.0, BRASS)
for side in (-1.0, 1.0):
    part.box(*sorted((side * 14.5, side * 15.8)), -d + 10.0, d - 10.0, -MAGAZINE_LENGTH + 14.0, -18.0, MAG)
part.prism("z", rounded_rect(-17.0, 17.0, -d - 2.0, d + 2.0, 4.5, per_corner=3), -MAGAZINE_LENGTH - 8.0,
           -MAGAZINE_LENGTH, DARK)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP))

kit.finish(ROOT, "goliath")
