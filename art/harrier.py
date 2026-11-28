"""Builds the Harrier, the burst-fire rifle: an original bullpup, its curved
30-round magazine behind the grip in a tan polymer body, a long trigger
guard under it, a black octagonal handguard and one rail over both, and a
three-prong flash hider. The Kestrel's heights (rail, bore, sight line) and
its irons, so it aims the same: a ghost-ring rear over the magazine and a
post with an orange dot between guard ears at the front of the rail. A
mount on the rail for the reflex, 2x and 3x.

Built for the game like the Kestrel (see rifle.py and gunkit.py): metres,
`size` (0.26 m) long, barrel along -Z in the file, centred: a bullpup is
shorter than the Kestrel for as long a barrel.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
charging handle forward on the left), IronSightRear, IronSightFront,
AimPoint, MuzzlePoint, SightMount and Magazine.

Saves art/harrier.blend and exports assets/models/weapons/harrier.glb. Run with:
blender --background --factory-startup --python harrier.py -- <repo root>
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import (Kit, Part, boolean, circle, empty, ghost_ring, place_mm, post, rail, rounded_polygon,  # noqa: E402
                    rounded_rect)

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 260.0
TRUE_LENGTH = 720.0
kit = Kit("Harrier", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres from y = 0 at the butt; the Kestrel's heights.
REAR_Y = 0.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
UPPER_TOP = 50.0
RAIL_TOP = 57.0
BORE_Z = 30.0
SIGHT_LINE_Z = 80.0
HALF_WIDTH = 17.0
BODY_FRONT = 448.0
HANDGUARD_FRONT = 590.0
BOLT_FACE_Y = 300.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 150.0
FRONT_POST_Y = (560.0, 565.0)
SIGHT_MOUNT_Y = 262.0
APERTURE_RADIUS = 4.6
RING_RADIUS = 6.0
POST_HALF_WIDTH = 4.5
EARS_X = (14.5, 16.5)
GRIP_ANGLE = math.radians(16.0)
GRIP_TOP = (276.0, -22.0)
MAGAZINE_TOP = (140.0, JOINT_Z)
MAGAZINE_RAKE = math.radians(4.0)
MAGAZINE_BEND = 0.0011
MAGAZINE_LENGTH = 185.0
MAGAZINE_HALF_DEPTH = 31.0

BODY = kit.material("Body", (0.24, 0.165, 0.09), roughness=0.75)
BODY_DARK = kit.material("BodyDark", (0.13, 0.09, 0.05), roughness=0.8)
RECEIVER = kit.material("Receiver", (0.028, 0.030, 0.033), roughness=0.38)
MAG = kit.material("Magazine", (0.05, 0.048, 0.045), roughness=0.7)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
COPPER = kit.material("Copper", (0.45, 0.16, 0.06), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The body: one tan shell from the butt to in front of the trigger, holding
# the action and the magazine. Its top is flat under the rail, its butt
# deep, its belly rising towards the front.
w = HALF_WIDTH
part = Part()
profile = [(REAR_Y + 8.0, -60.0), (REAR_Y + 8.0, 40.0), (REAR_Y + 16.0, UPPER_TOP), (BODY_FRONT - 8.0, UPPER_TOP),
           (BODY_FRONT, UPPER_TOP - 8.0), (BODY_FRONT, 2.0), (BODY_FRONT - 16.0, -12.0), (330.0, -20.0),
           (200.0, -26.0), (100.0, -30.0), (50.0, -46.0), (REAR_Y + 22.0, -62.0)]
part.prism("x", rounded_polygon(profile, 5.0, per_corner=3), -w, w, BODY)
body = part.to_object("Body")
part = Part()
# The ejection port on the right, the charging handle's slot on the left, a
# recess along each side, and the magazine's well from below.
part.box(w - 4.0, w + 1.0, 200.0, 262.0, 21.0, 39.0, BODY)
handle_y = 418.0
part.box(-w - 1.0, -w + 5.0, handle_y - BOLT_TRAVEL - 6.0, handle_y + 9.0, 29.0, 38.0, BODY)
for side in (-1.0, 1.0):
    recess = rounded_polygon([(30.0, -40.0), (30.0, 6.0), (110.0, 6.0), (110.0, -24.0), (70.0, -28.0)], 8.0)
    part.prism("x", recess, *sorted((side * (w - 1.5), side * (w + 2.0))), BODY)
part.box(-12.6, 12.6, MAGAZINE_TOP[0] - MAGAZINE_HALF_DEPTH - 1.5, MAGAZINE_TOP[0] + MAGAZINE_HALF_DEPTH + 3.0,
         -40.0, JOINT_Z + 0.5, BODY)
boolean(body, part.to_object("BodyCuts"))

# Dark panels: the action's cover over the port, and the front of the body.
part = Part()
part.box(-w - 0.6, w + 0.6, BODY_FRONT - 40.0, BODY_FRONT - 34.0, -4.0, UPPER_TOP - 1.0, BODY_DARK)
part.box(w - 0.2, w + 0.6, 192.0, 270.0, 18.0, 20.0, BODY_DARK)
part.box(w - 0.2, w + 0.6, 192.0, 270.0, 40.0, 42.0, BODY_DARK)
part.to_object("BodyTrim")

# The cheek rest on top of the butt, and the rubber butt pad.
part = Part()
part.prism("y", rounded_rect(-11.0, 11.0, UPPER_TOP - 2.0, UPPER_TOP + 4.0, 2.5, per_corner=3), 24.0, 118.0, RUBBER)
y = 30.0
while y + 3.0 <= 112.0:
    part.box(-11.5, 11.5, y, y + 3.0, UPPER_TOP + 3.0, UPPER_TOP + 5.0, RUBBER)
    y += 9.0
part.to_object("CheekRest")
part = Part()
part.prism("y", rounded_polygon([(-w - 0.5, -61.0), (w + 0.5, -61.0), (w + 0.5, 42.0), (-w - 0.5, 42.0)], 6.0),
           REAR_Y, REAR_Y + 9.0, RUBBER)
pad = part.to_object("ButtPad")
part = Part()
for i in range(9):
    z = -54.0 + 10.5 * i
    part.box(-22.0, 22.0, REAR_Y - 1.0, REAR_Y + 1.6, z, z + 3.5, RUBBER)
boolean(pad, part.to_object("ButtPadGrooves"))

# The handguard: octagonal round the barrel, two rows of slots each side.
part = Part()
part.prism("y", [(-12.0, 6.0), (12.0, 6.0), (19.0, 13.0), (19.0, 43.0), (12.0, UPPER_TOP), (-12.0, UPPER_TOP),
                 (-19.0, 43.0), (-19.0, 13.0)], BODY_FRONT, HANDGUARD_FRONT, RECEIVER)
handguard = part.to_object("Handguard")
part = Part()
for i in range(4):
    y0 = BODY_FRONT + 14.0 + 31.0 * i
    for side in (-1.0, 1.0):
        for z0, z1 in ((17.0, 25.0), (31.0, 39.0)):
            part.prism("x", rounded_rect(y0, y0 + 20.0, z0, z1, 3.5), *sorted((side * 16.0, side * 20.0)), RECEIVER)
boolean(handguard, part.to_object("HandguardSlots"))

part = Part()
rail(part, 118.0, HANDGUARD_FRONT - 2.0, UPPER_TOP, RAIL_TOP, RECEIVER)
part.to_object("Rail")

# The barrel, out of the front of the body, and its three-prong flash hider.
part = Part()
part.tube(9.0, 2.9, BOLT_FACE_Y, 650.0, 20.0, BORE_Z, STEEL)
part.cylinder("y", 12.5, (0.0, BORE_Z), HANDGUARD_FRONT, HANDGUARD_FRONT + 14.0, STEEL, segments=20)
part.to_object("Barrel")
part = Part()
part.tube(11.0, 4.5, 640.0, MUZZLE_Y, 40.0, BORE_Z, STEEL, segments=24)
hider = part.to_object("FlashHider")
part = Part()
for k in range(3):
    angle = math.pi / 2 + k * math.tau / 3
    cx, cz = 8.0 * math.cos(angle), BORE_Z + 8.0 * math.sin(angle)
    part.prism("y", circle((cx, cz), 3.2, 10), 668.0, MUZZLE_Y + 1.0, STEEL)
boolean(hider, part.to_object("FlashHiderSlots"))

# The bolt in the body, showing through the port; its charging handle rides
# forward on the left, under the rail.
part = Part()
part.box(-8.0, 8.0, BOLT_FACE_Y - 120.0, BOLT_FACE_Y, 21.0, 37.0, STEEL)
part.box(8.0, 8.8, BOLT_FACE_Y - 10.0, BOLT_FACE_Y, 28.0, 33.0, STEEL)
part.box(-6.0, -3.0, BOLT_FACE_Y, handle_y, 31.0, 35.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(-w - 1.5, -6.0, handle_y, handle_y + 6.0, 31.0, 36.0, STEEL)
part.prism("z", rounded_rect(-w - 12.0, -w - 1.5, handle_y - 4.0, handle_y + 10.0, 3.0, per_corner=3), 29.5, 37.5,
           RECEIVER)
part.to_object("ChargingHandle", origin=(-w, handle_y + 3.0, 33.5), parent=bolt)

# The grip, its long trigger guard, and the trigger.
part = Part()
sections = [(8.0, -17.0, 16.0, 12.5, 3.0), (-6.0, -18.0, 17.0, 13.0, 6.0), (-45.0, -18.5, 16.5, 13.5, 7.5),
            (-86.0, -17.5, 16.0, 13.0, 7.5), (-96.0, -19.0, 18.0, 14.5, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], BODY)
part.band([(420.0, -6.0), (412.0, -46.0), (396.0, -54.0), (310.0, -54.0), (294.0, -48.0), (280.0, -44.0)], 5.0, -6.5, 6.5, BODY)
part.to_object("Grip")
part = Part()
part.band([(318.0, -16.0), (317.0, -24.0), (318.5, -31.0), (322.0, -36.0), (326.0, -39.0)], 4.5, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 318.0, -16.0))

# Sling loops at the butt and the front of the body.
part = Part()
for y, z in ((40.0, -40.0), (BODY_FRONT - 20.0, 30.0)):
    for side in (-1.0, 1.0):
        part.ring("x", (y, z), 3.0, 5.5, *sorted((side * (w + 0.5), side * (w + 2.5))), STEEL, segments=14)
part.to_object("SlingLoops")

# The irons on the rail, the Kestrel's.
part = Part()
ghost_ring(part, REAR_SIGHT_Y, RAIL_TOP, SIGHT_LINE_Z, APERTURE_RADIUS, RING_RADIUS, RECEIVER)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
post(part, *FRONT_POST_Y, RAIL_TOP, SIGHT_LINE_Z, POST_HALF_WIDTH, EARS_X, RECEIVER, FRONT_DOT)
part.to_object("IronSightFront", origin=(0.0, FRONT_POST_Y[0] - 9.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The magazine, curved, behind the grip: built along its own axes and
# turned onto its rake.
bend = lambda v: MAGAZINE_BEND * v * v
d = MAGAZINE_HALF_DEPTH
part = Part()
levels = [-4.0 - (MAGAZINE_LENGTH - 4.0) * i / 10 for i in range(11)]
part.loft([[(x, u + bend(v), v) for x, u in rounded_rect(-11.5, 11.5, -d, d, 3.0, per_corner=3)] for v in levels],
          MAG, smooth=False)
part.prism("z", rounded_rect(-8.0, 8.0, -d + 2.0, d - 4.0, 2.0, per_corner=3), -4.0, 0.0, STEEL)
part.cylinder("y", 4.8, (0.0, -0.5), -d + 3.0, 14.0, BRASS)
part.prism("y", circle((0.0, -0.5), 2.9, 16), 14.0, 24.0, COPPER)
foot = bend(-MAGAZINE_LENGTH)
part.prism("z", rounded_rect(-13.0, 13.0, -d - 2.0 + foot, d + 4.0 + foot, 3.5, per_corner=3),
           -MAGAZINE_LENGTH - 7.0, -MAGAZINE_LENGTH, BODY_DARK)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP), rotation=(MAGAZINE_RAKE, 0.0, 0.0))

kit.finish(ROOT, "harrier")
