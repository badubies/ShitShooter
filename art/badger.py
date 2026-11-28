"""Builds the Badger, the heavy SMG: an original old-school design in
grey-green parkerized steel, a round receiver tube with a rail along its
top, a perforated jacket round the barrel, a straight 25-round stick
magazine in a well ahead of the trigger, brown bakelite grip panels, and a
loop stock of bent steel tube. The Wasp's heights (rail, bore, sight line)
and irons, so it aims the same: a ghost-ring rear on the receiver's rail
and a post with an orange dot between guard ears on a short rail at the
front of the jacket. A mount on the rail for the reflex and 2x.

Built for the game like the Wasp (see smg.py and gunkit.py): metres,
`size` (0.25 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
cocking knob on the left), IronSightRear, IronSightFront, AimPoint,
MuzzlePoint, SightMount and Magazine.

Saves art/badger.blend and exports assets/models/weapons/badger.glb. Run with:
blender --background --factory-startup --python badger.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import Kit, Part, boolean, circle, empty, place_mm, rail, rounded_polygon, rounded_rect  # noqa: E402

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 250.0
TRUE_LENGTH = 540.0
kit = Kit("Badger", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver tube; the Wasp's heights.
REAR_Y = -200.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
UPPER_TOP = 48.0
RAIL_TOP = 55.0
BORE_Z = 30.0
SIGHT_LINE_Z = 68.0
TUBE_RADIUS = UPPER_TOP - BORE_Z
TUBE_FRONT = 230.0
JACKET = (TUBE_FRONT, 326.0)
JACKET_RADIUS = 14.0
BOLT_FACE_Y = 176.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 10.0
FRONT_POST_Y = (304.0, 308.0)
SIGHT_MOUNT_Y = 100.0
APERTURE_RADIUS = 3.6
RING_RADIUS = 4.5
POST_HALF_WIDTH = 2.8
GRIP_ANGLE = math.radians(14.0)
GRIP_TOP = (80.0, 2.0)
MAGAZINE_TOP = (168.0, JOINT_Z)
MAGAZINE_LENGTH = 175.0
MAGAZINE_HALF_DEPTH = 18.0

PARKERIZED = kit.material("Steel", (0.05, 0.055, 0.045), roughness=0.6)
PARK_DARK = kit.material("SteelDark", (0.03, 0.033, 0.028), roughness=0.65)
BAKELITE = kit.material("Bakelite", (0.09, 0.035, 0.015), roughness=0.45)
MAG = kit.material("Magazine", (0.035, 0.036, 0.038), roughness=0.55)
STEEL = kit.material("BrightSteel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: a round tube, capped at the back, with the ejection port on
# the right and the cocking knob's slot on the left.
part = Part()
part.cylinder("y", TUBE_RADIUS, (0.0, BORE_Z), 0.0, TUBE_FRONT, PARKERIZED, segments=28)
receiver = part.to_object("Receiver")
part = Part()
knob_y = BOLT_FACE_Y - 30.0
part.box(0.0, TUBE_RADIUS + 2.0, 118.0, BOLT_FACE_Y - 4.0, 22.0, 38.0, PARKERIZED)
part.box(-TUBE_RADIUS - 2.0, -10.0, knob_y - BOLT_TRAVEL - 5.0, knob_y + 6.0, 27.0, 33.0, PARKERIZED)
boolean(receiver, part.to_object("ReceiverCuts"))
part = Part()
part.cylinder("y", TUBE_RADIUS + 1.5, (0.0, BORE_Z), -6.0, 4.0, PARK_DARK, segments=28)
part.cylinder("y", TUBE_RADIUS + 1.5, (0.0, BORE_Z), TUBE_FRONT - 6.0, TUBE_FRONT + 2.0, PARK_DARK, segments=28)
part.to_object("TubeCaps")

part = Part()
part.box(-7.0, 7.0, 4.0, TUBE_FRONT - 8.0, BORE_Z + 12.0, UPPER_TOP + 0.5, PARKERIZED)
rail(part, 4.0, TUBE_FRONT - 8.0, UPPER_TOP, RAIL_TOP, PARKERIZED, half=8.0)
part.to_object("Rail")

# The frame under the tube: the trigger housing and grip frame, and the
# magazine well ahead of the trigger.
part = Part()
part.prism("x", rounded_polygon([(40.0, BORE_Z - 6.0), (196.0, BORE_Z - 6.0), (196.0, -16.0), (144.0, -16.0),
                                 (140.0, -4.0), (52.0, -4.0), (40.0, 6.0)], 4.0, per_corner=3), -12.0, 12.0,
           PARKERIZED)
frame = part.to_object("Frame")
part = Part()
part.box(-9.6, 9.6, MAGAZINE_TOP[0] - MAGAZINE_HALF_DEPTH - 1.0, MAGAZINE_TOP[0] + MAGAZINE_HALF_DEPTH + 1.0,
         -20.0, JOINT_Z + 0.5, PARKERIZED)
boolean(frame, part.to_object("MagazineWell"))

# The perforated barrel jacket, a short rail at its front for the front
# sight, and the barrel's end out of it.
part = Part()
part.cylinder("y", JACKET_RADIUS, (0.0, BORE_Z), *JACKET, PARKERIZED, segments=24)
jacket = part.to_object("Jacket")
part = Part()
for i in range(4):
    y = JACKET[0] + 16.0 + 18.0 * i
    for k in range(6):
        angle = math.radians(-60.0 + 60.0 * (k % 3)) + (math.pi if k >= 3 else 0.0)
        dx, dz = math.cos(angle), math.sin(angle)
        part.cylinder("x" if abs(dx) > 0.5 else "z", 4.0, (y, BORE_Z + dz * 10.0) if abs(dx) > 0.5 else (0.0, y),
                      *sorted((dx * 8.0, dx * 20.0)) if abs(dx) > 0.5 else sorted((BORE_Z + dz * 8.0,
                                                                                  BORE_Z + dz * 20.0)),
                      PARKERIZED, segments=10)
part.cylinder("y", 10.0, (0.0, BORE_Z), JACKET[0] + 8.0, JACKET[1] - 8.0, PARKERIZED, segments=20)
boolean(jacket, part.to_object("JacketHoles"))
part = Part()
part.box(-7.0, 7.0, 294.0, JACKET[1], BORE_Z + 10.0, UPPER_TOP + 0.5, PARKERIZED)
rail(part, 294.0, JACKET[1], UPPER_TOP, RAIL_TOP, PARKERIZED, half=8.0)
part.to_object("FrontRail")
part = Part()
part.tube(7.5, 3.0, BOLT_FACE_Y, MUZZLE_Y, 14.0, BORE_Z, STEEL)
part.cylinder("y", 9.5, (0.0, BORE_Z), JACKET[1], JACKET[1] + 4.0, PARK_DARK, segments=20)
part.to_object("Barrel")

# The loop stock: a bent steel tube from the back of the receiver round to
# a butt plate, and the tube's foot under the receiver.
part = Part()
loop = [(-2.0, BORE_Z), (-60.0, BORE_Z - 2.0), (REAR_Y + 14.0, BORE_Z - 6.0), (REAR_Y + 6.0, BORE_Z - 12.0),
        (REAR_Y + 6.0, -26.0), (REAR_Y + 14.0, -34.0), (-80.0, -18.0), (48.0, 2.0)]
part.band(loop, 8.0, -4.0, 4.0, PARK_DARK)
part.prism("y", rounded_rect(-13.0, 13.0, -42.0, BORE_Z - 2.0, 5.0), REAR_Y, REAR_Y + 6.0, RUBBER)
part.to_object("Stock")

# The bolt, showing through the port, and the cocking knob on the left.
part = Part()
part.cylinder("y", 10.0, (0.0, BORE_Z), BOLT_FACE_Y - BOLT_TRAVEL - 10.0, BOLT_FACE_Y, STEEL, segments=18)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.cylinder("x", 2.5, (knob_y, BORE_Z), -TUBE_RADIUS - 6.0, -8.0, STEEL, segments=10)
part.cylinder("x", 6.0, (knob_y, BORE_Z), -TUBE_RADIUS - 13.0, -TUBE_RADIUS - 5.0, PARK_DARK, segments=16)
part.to_object("CockingKnob", origin=(-TUBE_RADIUS, knob_y, BORE_Z), parent=bolt)

# The grip with bakelite panels, the trigger guard and the trigger.
part = Part()
sections = [(6.0, -16.0, 15.0, 12.0, 3.0), (-6.0, -17.0, 16.0, 12.5, 5.0), (-50.0, -17.5, 16.0, 13.0, 6.0),
            (-86.0, -17.0, 15.5, 13.0, 6.0), (-94.0, -18.0, 17.0, 14.0, 5.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], PARKERIZED)
part.to_object("Grip")
part = Part()
for side in (-1.0, 1.0):
    part.loft([[on_grip(x, u, v) for x, u in rounded_rect(*sorted((side * 11.5, side * 14.0)), -14.0, 13.0, 1.0,
                                                           per_corner=2)]
               for v in (-12.0, -84.0)], BAKELITE)
part.to_object("GripPanels")
part = Part()
part.band([(142.0, -4.0), (140.0, -22.0), (132.0, -30.0), (106.0, -32.0), (96.0, -20.0)], 4.5, -6.0, 6.0,
          PARKERIZED)
part.to_object("TriggerGuard")
part = Part()
part.band([(112.0, -4.0), (111.3, -10.0), (112.1, -16.0), (114.0, -21.0), (116.8, -24.0)], 4.0, -2.8, 2.8, STEEL)
part.to_object("Trigger", origin=(0.0, 112.0, -4.0))

# The irons, the Wasp's: the rear on the receiver's rail, the front on the jacket's.
part = Part()
part.box(-9.0, 9.0, REAR_SIGHT_Y - 6.0, REAR_SIGHT_Y + 8.0, RAIL_TOP, RAIL_TOP + 4.0, PARKERIZED)
part.box(-2.5, 2.5, REAR_SIGHT_Y - 1.0, REAR_SIGHT_Y + 3.0, RAIL_TOP + 3.5, SIGHT_LINE_Z - RING_RADIUS + 0.5,
         PARKERIZED)
part.ring("y", (0.0, SIGHT_LINE_Z), APERTURE_RADIUS, RING_RADIUS, REAR_SIGHT_Y, REAR_SIGHT_Y + 2.0, PARKERIZED)
for side in (-1.0, 1.0):
    part.prism("y", [(side * 7.0, RAIL_TOP + 3.5), (side * 8.5, RAIL_TOP + 3.5), (side * 8.5, SIGHT_LINE_Z - 4.0),
                     (side * 7.0, SIGHT_LINE_Z - 3.0)], REAR_SIGHT_Y - 4.0, REAR_SIGHT_Y + 6.0, PARKERIZED)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
y0, y1 = FRONT_POST_Y
part.box(-9.0, 9.0, y0 - 7.0, y1 + 7.0, RAIL_TOP, RAIL_TOP + 4.0, PARKERIZED)
part.prism("x", [(y0, RAIL_TOP + 3.5), (y1, RAIL_TOP + 3.5), (y1, SIGHT_LINE_Z - 2.0), (y0 + 2.0, SIGHT_LINE_Z),
                 (y0, SIGHT_LINE_Z)], -POST_HALF_WIDTH, POST_HALF_WIDTH, PARKERIZED)
part.cylinder("y", 1.3, (0.0, SIGHT_LINE_Z - 1.9), y0 - 0.15, y0 + 0.2, FRONT_DOT, segments=12)
for side in (-1.0, 1.0):
    part.prism("x", [(y0 - 4.0, RAIL_TOP + 3.5), (y1 + 4.0, RAIL_TOP + 3.5), (y1 + 4.0, SIGHT_LINE_Z - 2.0),
                     (y1, SIGHT_LINE_Z + 2.0), (y0 - 1.0, SIGHT_LINE_Z + 2.0), (y0 - 4.0, SIGHT_LINE_Z - 1.0)],
               *sorted((side * 9.0, side * 10.5)), PARKERIZED)
part.to_object("IronSightFront", origin=(0.0, y0 - 7.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The magazine: a straight steel stick, ribbed down its sides, a fat round in its lips.
d = MAGAZINE_HALF_DEPTH
part = Part()
part.prism("z", rounded_rect(-9.0, 9.0, -d, d, 1.5, per_corner=2), -MAGAZINE_LENGTH, -3.0, MAG)
for side in (-1.0, 1.0):
    part.box(*sorted((side * 8.5, side * 9.8)), -2.5, 2.5, -MAGAZINE_LENGTH + 10.0, -26.0, MAG)
part.prism("z", rounded_rect(-6.0, 6.0, -d + 2.0, d - 3.0, 1.5, per_corner=2), -3.0, 0.0, STEEL)
part.cylinder("y", 5.6, (0.0, -0.5), -d + 2.0, 10.0, BRASS)
part.prism("z", rounded_rect(-10.5, 10.5, -d - 1.5, d + 1.5, 2.0, per_corner=2), -MAGAZINE_LENGTH - 5.0,
           -MAGAZINE_LENGTH, PARK_DARK)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP))

kit.finish(ROOT, "badger")
