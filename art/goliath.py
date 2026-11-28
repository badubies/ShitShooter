"""Builds the Goliath, the anti-materiel rifle: an original bolt action for a
huge cartridge, built to look it. A massive slab-sided receiver, fluted
along its sides, with a long rail along its top; a fat squared shroud with
big lightening cuts round a heavy barrel; a huge three-chamber muzzle brake;
a heavy bipod folded along the shroud; a fat four-round magazine; a big
bolt with a rubber-knobbed handle; and a skeleton stock with a raised cheek
piece, a monopod and a thick recoil pad. The Longbow's heights (bore, rail,
sight line), bolt and irons, so it aims and works the same. The rail takes
the reflex, 2x, 3x and scope.

The bolt is drawn back out of the receiver after each shot, a long way on a
rifle this long (0.085 of its length, as src/player.rs moves it), so behind
the receiver the stock stays low, under the bolt's path, as far as the bolt
goes; the cheek piece starts behind that.

Built for the game like the Longbow (see sniper.py and gunkit.py): metres,
`size` (0.52 m) long, barrel along -Z in the file, centred.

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

LENGTH = 520.0
TRUE_LENGTH = 1500.0
kit = Kit("Goliath", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver; the Longbow's heights.
REAR_Y = -400.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
BORE_Z = 0.0
HALF_WIDTH = 33.0
RECEIVER_TOP = 15.0
RECEIVER_BOTTOM = -80.0
RECEIVER_FRONT = 330.0
SHROUD = (RECEIVER_FRONT, 820.0)
SHROUD_HALF_WIDTH = 38.0
SHROUD_BOTTOM = -64.0
BRAKE = (950.0, MUZZLE_Y)
RAIL_TOP = 26.0
SIGHT_LINE_Z = RAIL_TOP + 26.0
BOLT_FACE_Y = 300.0
BOLT_RADIUS = 14.0
BOLT_SHROUD = (-64.0, 19.0)
# How far back the bolt is drawn (BOLT_ACTION_TRAVEL in src/player.rs); the
# stock keeps out of its way that far behind the receiver, and a little more.
BOLT_TRAVEL = 0.085 * TRUE_LENGTH
BOLT_CLEAR_Y = BOLT_SHROUD[0] - BOLT_TRAVEL - 20.0
BOLT_CLEAR_Z = -BOLT_SHROUD[1] - 6.0
HANDLE_Y = 26.0
HANDLE_DOWN = math.radians(35.0)
REAR_SIGHT_Y = 230.0
FRONT_SIGHT_Y = 770.0
FRONT_POST_Y = (FRONT_SIGHT_Y + 9.0, FRONT_SIGHT_Y + 14.0)
APERTURE_RADIUS = 4.6
RING_RADIUS = 6.0
POST_HALF_WIDTH = 4.7
EARS_X = (14.5, 16.5)
SIGHT_MOUNT_Y = 240.0
GRIP_ANGLE = math.radians(18.0)
GRIP_TOP = (40.0, RECEIVER_BOTTOM)
MAGAZINE_TOP = (200.0, RECEIVER_BOTTOM + 18.0)
MAGAZINE_LENGTH = 104.0
MAGAZINE_HALF_DEPTH = 64.0
MAGAZINE_HALF_WIDTH = 23.0

RECEIVER = kit.material("Receiver", (0.04, 0.042, 0.046), roughness=0.45)
SHROUD_GREY = kit.material("Shroud", (0.065, 0.068, 0.072), roughness=0.5)
DARK = kit.material("Dark", (0.02, 0.021, 0.023), roughness=0.6)
BOLT = kit.material("Bolt", (0.16, 0.165, 0.17), roughness=0.25)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
MAG = kit.material("Magazine", (0.04, 0.041, 0.044), roughness=0.6)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
COPPER = kit.material("Copper", (0.45, 0.16, 0.06), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: a massive slab, chamfered along its top and bottom, the
# bolt's channel through it, the port on the right, the handle's notch at
# its back on the right, the magazine's well in its floor, and deep flutes
# along both sides.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w + 6.0, RECEIVER_BOTTOM), (w - 6.0, RECEIVER_BOTTOM), (w, RECEIVER_BOTTOM + 6.0),
                 (w, RECEIVER_TOP - 8.0), (w - 8.0, RECEIVER_TOP), (-w + 8.0, RECEIVER_TOP), (-w, RECEIVER_TOP - 8.0),
                 (-w, RECEIVER_BOTTOM + 6.0)], 0.0, RECEIVER_FRONT, RECEIVER)
receiver = part.to_object("Receiver")
part = Part()
part.cylinder("y", BOLT_SHROUD[1] + 1.0, (0.0, BORE_Z), -1.0, 40.0, RECEIVER, segments=28)
part.cylinder("y", BOLT_RADIUS + 1.0, (0.0, BORE_Z), -1.0, RECEIVER_FRONT - 16.0, RECEIVER, segments=24)
part.box(0.0, w + 2.0, 100.0, 240.0, -10.0, 13.0, RECEIVER)
sector = [(0.0, BORE_Z)] + [(44.0 * math.cos(math.radians(a)), BORE_Z + 44.0 * math.sin(math.radians(a)))
                            for a in range(-52, 47, 6)]
part.prism("y", sector, -1.0, HANDLE_Y + 13.0, RECEIVER)
part.box(-MAGAZINE_HALF_WIDTH - 0.6, MAGAZINE_HALF_WIDTH + 0.6, MAGAZINE_TOP[0] - MAGAZINE_HALF_DEPTH - 1.0,
         MAGAZINE_TOP[0] + MAGAZINE_HALF_DEPTH + 1.0, RECEIVER_BOTTOM - 2.0, MAGAZINE_TOP[1] + 1.0, RECEIVER)
for i in range(4):
    for side in (-1.0, 1.0):
        part.prism("x", rounded_rect(250.0, 316.0, -70.0 + 13.0 * i, -63.0 + 13.0 * i, 3.0),
                   *sorted((side * (w - 2.0), side * (w + 1.0))), RECEIVER)
    for side in (-1.0, 1.0):
        part.prism("x", rounded_rect(56.0, 150.0, -70.0 + 13.0 * i, -63.0 + 13.0 * i, 3.0),
                   *sorted((side * (w - 2.0), side * (w + 1.0))), RECEIVER)
boolean(receiver, part.to_object("ReceiverCuts"))
part = Part()
for y in (12.0, 316.0):
    for z in (-70.0, 4.0):
        for side in (-1.0, 1.0):
            part.cylinder("x", 3.2, (y, z), *sorted((side * w, side * (w + 1.5))), STEEL, segments=12)
part.to_object("ReceiverPins")
part = Part()
part.box(-9.0, 9.0, -2.0, SHROUD[1] - 2.0, RECEIVER_TOP - 1.0, RAIL_TOP - 1.0, RECEIVER)
rail(part, -2.0, SHROUD[1] - 2.0, RAIL_TOP - 7.0, RAIL_TOP, RECEIVER, half=11.0)
part.to_object("Rail")

# The shroud: squared and fat round the barrel, big rounded cuts along each
# side and a row of holes underneath; a heavy barrel out of it, and the huge
# brake on its end, three chambers cut through it and a cap at its face.
part = Part()
part.prism("y", rounded_rect(-SHROUD_HALF_WIDTH, SHROUD_HALF_WIDTH, SHROUD_BOTTOM, RAIL_TOP - 7.0, 8.0), *SHROUD,
           SHROUD_GREY)
shroud = part.to_object("Shroud")
part = Part()
for i in range(6):
    y0 = SHROUD[0] + 34.0 + 74.0 * i
    for side in (-1.0, 1.0):
        part.prism("x", rounded_rect(y0, y0 + 52.0, -48.0, 6.0, 14.0), *sorted((side * 24.0, side * 42.0)),
                   SHROUD_GREY)
    part.prism("z", rounded_rect(-10.0, 10.0, y0 + 10.0, y0 + 42.0, 9.0), SHROUD_BOTTOM - 4.0, SHROUD_BOTTOM + 14.0,
               SHROUD_GREY)
boolean(shroud, part.to_object("ShroudCuts"))
part = Part()
part.cylinder("y", 22.0, (0.0, BORE_Z), SHROUD[0] - 10.0, BRAKE[0] + 8.0, STEEL, segments=28)
part.cylinder("y", 27.0, (0.0, BORE_Z), SHROUD[1], BRAKE[0] + 8.0, STEEL, segments=28)
part.cylinder("y", 34.0, (0.0, BORE_Z), SHROUD[1], SHROUD[1] + 24.0, DARK, segments=28)
part.to_object("Barrel")
part = Part()
part.prism("y", rounded_rect(-50.0, 50.0, -34.0, 30.0, 9.0), *BRAKE, DARK)
brake = part.to_object("MuzzleBrake")
part = Part()
for y0 in (BRAKE[0] + 14.0, BRAKE[0] + 54.0, BRAKE[0] + 94.0):
    part.box(-52.0, 52.0, y0, y0 + 28.0, -22.0, 20.0, DARK)
part.cylinder("y", 10.0, (0.0, BORE_Z), BRAKE[0] - 1.0, BRAKE[1] + 1.0, DARK, segments=18)
boolean(brake, part.to_object("BrakeChambers"))

# The bipod: a clamp round the shroud's front, and two heavy legs folded
# back along under it, with big feet.
part = Part()
part.prism("y", rounded_rect(-SHROUD_HALF_WIDTH - 5.0, SHROUD_HALF_WIDTH + 5.0, SHROUD_BOTTOM - 10.0,
                             RAIL_TOP - 8.0, 10.0), SHROUD[1] - 70.0, SHROUD[1] - 40.0, DARK)
for side in (-1.0, 1.0):
    x = side * 22.0
    part.cylinder("y", 8.0, (x, SHROUD_BOTTOM - 12.0), SHROUD[0] + 110.0, SHROUD[1] - 60.0, STEEL, segments=14)
    part.cylinder("y", 10.0, (x, SHROUD_BOTTOM - 12.0), SHROUD[1] - 190.0, SHROUD[1] - 160.0, DARK, segments=14)
    part.prism("y", rounded_rect(x - 14.0, x + 14.0, SHROUD_BOTTOM - 26.0, SHROUD_BOTTOM - 4.0, 6.0),
                    SHROUD[0] + 80.0, SHROUD[0] + 112.0, RUBBER)
part.to_object("Bipod")

# The stock: a skeleton frame off the back of the receiver. Behind the
# receiver its top stays under the bolt's path for as far as the bolt goes,
# then rises to the cheek piece's posts; a monopod under the butt, and a
# thick recoil pad.
STOCK_BACK = REAR_Y + 40.0
part = Part()
outline = [(0.0, RECEIVER_BOTTOM + 4.0), (0.0, BOLT_CLEAR_Z), (BOLT_CLEAR_Y, BOLT_CLEAR_Z),
           (BOLT_CLEAR_Y - 40.0, 4.0), (STOCK_BACK, 4.0), (STOCK_BACK, -176.0), (-230.0, -150.0),
           (-80.0, RECEIVER_BOTTOM - 16.0)]
part.prism("x", rounded_polygon(outline, 10.0), -23.0, 23.0, DARK)
stock = part.to_object("Stock")
part = Part()
part.prism("x", rounded_polygon([(-90.0, -60.0), (BOLT_CLEAR_Y + 10.0, -60.0), (BOLT_CLEAR_Y - 46.0, -24.0),
                                 (STOCK_BACK + 40.0, -24.0), (STOCK_BACK + 40.0, -130.0), (-240.0, -122.0),
                                 (-130.0, -90.0)], 12.0), -30.0, 30.0, DARK)
boolean(stock, part.to_object("StockHole"))
part = Part()
cheek = (STOCK_BACK + 10.0, BOLT_CLEAR_Y - 50.0)
part.prism("y", rounded_rect(-19.0, 19.0, 14.0, 30.0, 6.0), *cheek, RECEIVER)
for y in (cheek[0] + 16.0, cheek[1] - 16.0):
    part.cylinder("z", 5.0, (0.0, y), 2.0, 15.0, STEEL, segments=12)
part.cylinder("z", 9.0, (0.0, STOCK_BACK + 40.0), -214.0, -170.0, STEEL, segments=16)
part.cylinder("z", 16.0, (0.0, STOCK_BACK + 40.0), -226.0, -214.0, RUBBER, segments=18)
part.prism("y", rounded_rect(-28.0, 28.0, -184.0, 12.0, 10.0), REAR_Y, STOCK_BACK, RUBBER)
for i in range(6):
    z = -172.0 + 30.0 * i
    part.box(-29.0, 29.0, REAR_Y, REAR_Y + 3.0, z, z + 6.0, RUBBER)
part.to_object("StockFittings")

# The grip, the trigger guard and the trigger.
part = Part()
sections = [(8.0, -19.0, 19.0, 15.0, 3.0), (-6.0, -20.0, 20.0, 15.5, 7.0), (-45.0, -20.5, 19.5, 16.0, 8.5),
            (-88.0, -19.5, 19.0, 15.5, 8.5), (-100.0, -21.0, 21.0, 17.0, 7.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], DARK)
part.band([(112.0, RECEIVER_BOTTOM + 5.0), (110.0, -114.0), (100.0, -122.0), (76.0, -124.0), (58.0, -116.0),
           (46.0, -108.0)], 6.0, -7.5, 7.5, RECEIVER)
part.to_object("Grip")
part = Part()
part.band([(88.0, -78.0), (87.3, -85.0), (88.1, -92.0), (90.0, -98.0), (93.0, -102.0)], 5.0, -3.5, 3.5, STEEL)
part.to_object("Trigger", origin=(0.0, 88.0, -78.0))

# The bolt: a big body in the receiver, the fat shroud at its back, and the
# handle, built straight out to the right and turned down.
part = Part()
part.cylinder("y", BOLT_RADIUS, (0.0, BORE_Z), -2.0, BOLT_FACE_Y, BOLT, segments=28)
for k in range(6):
    a = math.radians(30.0 + 60.0 * k)
    c, s = math.cos(a), math.sin(a)
    flute = [(c * r + s * u, BORE_Z + s * r - c * u) for r, u in ((12.8, -2.0), (12.8, 2.0), (14.6, 2.0),
                                                                     (14.6, -2.0))]
    part.prism("y", flute, 60.0, 260.0, RECEIVER)
part.box(13.0, 14.6, BOLT_FACE_Y - 18.0, BOLT_FACE_Y - 1.0, BORE_Z - 3.5, BORE_Z + 3.5, BOLT)
shroud_y, shroud_r = BOLT_SHROUD
part.loft([[(x, y, z) for x, z in circle((0.0, BORE_Z), r, 28)]
           for y, r in ((-1.0, shroud_r - 2.0), (-8.0, shroud_r), (shroud_y + 12.0, shroud_r),
                        (shroud_y + 4.0, shroud_r - 4.0), (shroud_y, shroud_r - 8.0))], RECEIVER)
part.cylinder("y", 4.0, (0.0, BORE_Z), shroud_y - 0.6, shroud_y + 1.0, FRONT_DOT, segments=12)
bolt = part.to_object("Bolt", origin=(0.0, 0.0, BORE_Z))
part = Part()
part.cylinder("y", BOLT_RADIUS + 1.5, (0.0, BORE_Z), HANDLE_Y - 11.0, HANDLE_Y + 11.0, BOLT, segments=28)
sweep = lambda x: HANDLE_Y - 0.2 * max(x - 12.0, 0.0)
part.loft([[(x, sweep(x) + r * math.cos(t), BORE_Z + r * math.sin(t)) for t in (i * math.tau / 14 for i in range(14))]
           for x, r in ((10.0, 7.5), (36.0, 6.5), (58.0, 6.2))], BOLT)
knob_y = sweep(58.0)
part.loft([[(x, knob_y + r * math.cos(t), BORE_Z + r * math.sin(t)) for t in (i * math.tau / 20 for i in range(20))]
           for x, r in ((56.0, 6.0), (58.0, 12.0), (62.0, 15.0), (80.0, 15.0), (84.0, 12.0), (86.0, 6.5))], RUBBER)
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

# The magazine: a fat steel box for four huge rounds, the top one showing,
# ribbed down its sides, with a thick base plate.
d, h = MAGAZINE_HALF_DEPTH, MAGAZINE_HALF_WIDTH
part = Part()
part.prism("z", rounded_rect(-h, h, -d, d, 4.0, per_corner=3), -MAGAZINE_LENGTH, 0.0, MAG)
part.cylinder("y", 12.0, (0.0, 4.0), -d + 4.0, d - 20.0, BRASS)
part.prism("y", circle((0.0, 4.0), 8.0, 18), d - 20.0, d - 4.0, COPPER)
for side in (-1.0, 1.0):
    for k in range(3):
        y0 = -d + 12.0 + 36.0 * k
        part.box(*sorted((side * (h - 0.5), side * (h + 1.2))), y0, y0 + 26.0, -MAGAZINE_LENGTH + 16.0, -26.0, MAG)
part.prism("z", rounded_rect(-h - 2.5, h + 2.5, -d - 3.0, d + 3.0, 5.0, per_corner=3), -MAGAZINE_LENGTH - 10.0,
           -MAGAZINE_LENGTH, DARK)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP))

kit.finish(ROOT, "goliath")
