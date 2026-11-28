"""Builds the Hornet, the bullet hose: an original compact SMG in olive
polymer, its long 45-round magazine fed up through the pistol grip, a
vertical foregrip under a short slotted handguard, a wire stock pulled out
behind, and a stubby barrel with a cone flash hider. The Wasp's heights
(rail, bore, sight line) and irons, so it aims the same: a ghost-ring rear
and a post with an orange dot between guard ears, both on the rail. A mount
on the rail for the reflex and 2x.

Built for the game like the Wasp (see smg.py and gunkit.py): metres,
`size` (0.22 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs): Bolt (with the
charging handle on the left), IronSightRear, IronSightFront, AimPoint,
MuzzlePoint, SightMount and Magazine.

Saves art/hornet.blend and exports assets/models/weapons/hornet.glb. Run with:
blender --background --factory-startup --python hornet.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import Kit, Part, boolean, circle, empty, place_mm, rail, rounded_polygon, rounded_rect  # noqa: E402

ROOT = sys.argv[sys.argv.index("--") + 1]

LENGTH = 220.0
TRUE_LENGTH = 470.0
kit = Kit("Hornet", LENGTH, TRUE_LENGTH)

# Laid out in true millimetres: y = 0 at the rear of the receiver; the Wasp's heights.
REAR_Y = -150.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
UPPER_TOP = 48.0
RAIL_TOP = 55.0
BORE_Z = 30.0
SIGHT_LINE_Z = 68.0
HALF_WIDTH = 15.0
RECEIVER_FRONT = 200.0
HANDGUARD_FRONT = 262.0
BOLT_FACE_Y = 150.0
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
REAR_SIGHT_Y = 8.0
FRONT_POST_Y = (245.0, 249.0)
SIGHT_MOUNT_Y = 95.0
APERTURE_RADIUS = 3.6
RING_RADIUS = 4.5
POST_HALF_WIDTH = 2.8
# The grip slants back; the magazine goes up through it, on the same slant.
GRIP_ANGLE = math.radians(12.0)
GRIP_TOP = (78.0, -2.0)
# On the grip's middle line where it meets the receiver's joint.
MAGAZINE_TOP = (GRIP_TOP[0] + (JOINT_Z - GRIP_TOP[1]) * math.tan(GRIP_ANGLE), JOINT_Z)
MAGAZINE_RAKE = -GRIP_ANGLE
MAGAZINE_LENGTH = 230.0
MAGAZINE_HALF_DEPTH = 13.0

OLIVE = kit.material("Polymer", (0.075, 0.08, 0.035), roughness=0.8)
OLIVE_DARK = kit.material("PolymerDark", (0.04, 0.045, 0.02), roughness=0.85)
RECEIVER = kit.material("Receiver", (0.028, 0.030, 0.033), roughness=0.38)
MAG = kit.material("Magazine", (0.04, 0.041, 0.044), roughness=0.7)
RUBBER = kit.material("Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# The receiver: a black upper under the rail on an olive lower, the
# magazine's well opening in the lower's floor over the grip.
w = HALF_WIDTH
part = Part()
part.prism("y", [(-w, JOINT_Z), (w, JOINT_Z), (w, UPPER_TOP - 4.0), (w - 4.0, UPPER_TOP), (-w + 4.0, UPPER_TOP),
                 (-w, UPPER_TOP - 4.0)], 0.0, RECEIVER_FRONT, RECEIVER)
upper = part.to_object("Upper")
part = Part()
handle_y = BOLT_FACE_Y - 14.0
part.box(0.0, w + 1.0, 96.0, BOLT_FACE_Y - 4.0, 22.0, 38.0, RECEIVER)
part.box(-w - 1.0, -w + 5.0, handle_y - BOLT_TRAVEL - 3.0, handle_y + 9.0, 29.0, 36.0, RECEIVER)
boolean(upper, part.to_object("UpperCuts"))

part = Part()
part.prism("x", rounded_polygon([(0.0, JOINT_Z), (RECEIVER_FRONT, JOINT_Z), (RECEIVER_FRONT, -2.0),
                                 (170.0, -10.0), (12.0, -10.0), (0.0, -2.0)], 5.0, per_corner=3),
           -w + 1.0, w - 1.0, OLIVE)
lower = part.to_object("Lower")
part = Part()
part.box(-11.0, 11.0, MAGAZINE_TOP[0] - MAGAZINE_HALF_DEPTH - 6.0, MAGAZINE_TOP[0] + MAGAZINE_HALF_DEPTH + 2.0,
         -20.0, JOINT_Z + 0.5, OLIVE)
boolean(lower, part.to_object("MagazineWell"))

part = Part()
rail(part, 4.0, HANDGUARD_FRONT - 2.0, UPPER_TOP, RAIL_TOP, RECEIVER, half=8.0)
part.to_object("Rail")

# A short handguard, slotted along its sides, and the vertical foregrip.
part = Part()
part.prism("y", [(-12.0, 4.0), (12.0, 4.0), (16.0, 10.0), (16.0, 44.0), (12.0, UPPER_TOP), (-12.0, UPPER_TOP),
                 (-16.0, 44.0), (-16.0, 10.0)], RECEIVER_FRONT, HANDGUARD_FRONT, OLIVE)
handguard = part.to_object("Handguard")
part = Part()
for i in range(3):
    y0 = RECEIVER_FRONT + 8.0 + 18.0 * i
    for side in (-1.0, 1.0):
        part.prism("x", rounded_rect(y0, y0 + 10.0, 20.0, 36.0, 3.0), *sorted((side * 13.0, side * 18.0)), OLIVE)
boolean(handguard, part.to_object("HandguardSlots"))
part = Part()
rings = []
for i, (z, half, depth) in enumerate([(5.0, 10.0, 13.0), (-4.0, 9.0, 12.0), (-40.0, 10.0, 12.5),
                                      (-74.0, 10.5, 13.0), (-82.0, 12.0, 14.5)]):
    rings.append([(x, 232.0 + u, z) for x, u in rounded_rect(-half, half, -depth, depth, 6.0, per_corner=3)])
part.loft(rings, OLIVE_DARK)
for i in range(4):
    z = -14.0 - 14.0 * i
    part.box(-11.0, 11.0, 232.0 - 14.0, 232.0 - 11.5, z - 4.0, z, OLIVE_DARK)
part.to_object("Foregrip")

# The barrel and its cone flash hider.
part = Part()
part.tube(7.5, 2.6, BOLT_FACE_Y, 300.0, 16.0, BORE_Z, STEEL)
part.to_object("Barrel")
part = Part()
rings = [[(x, y, z) for x, z in circle((0.0, BORE_Z), r, 20)] for y, r in ((288.0, 8.0), (MUZZLE_Y, 11.5))]
part.loft(rings, STEEL, smooth=True)
hider = part.to_object("FlashHider")
part = Part()
part.cylinder("y", 6.5, (0.0, BORE_Z), 296.0, MUZZLE_Y + 1.0, STEEL, segments=20)
boolean(hider, part.to_object("FlashHiderBore"))

# The wire stock, pulled out: two rods from the receiver's sides back to a
# bent wire butt with a rubber pad on it.
part = Part()
for side in (-1.0, 1.0):
    part.cylinder("y", 3.2, (side * 10.0, 17.0), REAR_Y + 6.0, 4.0, STEEL, segments=10)
    part.box(side * 10.0 - 2.5, side * 10.0 + 2.5, REAR_Y + 2.0, REAR_Y + 8.0, -40.0, 20.0, STEEL)
part.box(-13.0, 13.0, -4.0, 2.0, 10.0, 24.0, RECEIVER)
part.prism("y", rounded_rect(-14.0, 14.0, -44.0, 22.0, 5.0), REAR_Y, REAR_Y + 4.0, RUBBER)
part.to_object("Stock")

# The bolt, showing through the port, and the charging handle on the left.
part = Part()
part.box(-7.0, 7.0, BOLT_FACE_Y - BOLT_TRAVEL - 4.0, BOLT_FACE_Y, 21.0, 37.0, STEEL)
part.box(7.0, 7.8, BOLT_FACE_Y - 10.0, BOLT_FACE_Y, 27.0, 32.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(-w - 1.5, -7.0, handle_y, handle_y + 5.0, 30.0, 35.0, STEEL)
part.prism("z", rounded_rect(-w - 11.0, -w - 1.5, handle_y - 3.0, handle_y + 8.0, 2.5, per_corner=3), 28.5, 36.5,
           RECEIVER)
part.to_object("ChargingHandle", origin=(-w, handle_y + 2.5, 32.5), parent=bolt)

# The grip, hollow for the magazine, with its trigger guard, and the trigger.
part = Part()
sections = [(8.0, -16.0, 17.0, 13.5, 3.0), (-6.0, -17.0, 18.0, 14.0, 6.0), (-50.0, -17.5, 17.5, 14.0, 7.0),
            (-88.0, -17.0, 17.0, 14.0, 7.0), (-96.0, -18.5, 18.5, 15.0, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], OLIVE)
grip = part.to_object("Grip")
part = Part()
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-10.5, 10.5, -MAGAZINE_HALF_DEPTH - 0.5,
                                                         MAGAZINE_HALF_DEPTH + 0.5, 2.0, per_corner=2)]
           for v in (12.0, -110.0)], OLIVE, smooth=False)
boolean(grip, part.to_object("GripWell"))
part = Part()
part.band([(140.0, -10.0), (138.0, -26.0), (130.0, -34.0), (104.0, -36.0), (96.0, -24.0)], 4.5, -6.0, 6.0, OLIVE)
part.to_object("TriggerGuard")
part = Part()
part.band([(110.0, -10.0), (109.3, -16.0), (110.1, -22.0), (112.0, -27.0), (114.8, -30.0)], 4.0, -2.8, 2.8, STEEL)
part.to_object("Trigger", origin=(0.0, 110.0, -10.0))

# The irons on the rail, the Wasp's.
part = Part()
part.box(-9.0, 9.0, REAR_SIGHT_Y - 6.0, REAR_SIGHT_Y + 8.0, RAIL_TOP, RAIL_TOP + 4.0, RECEIVER)
part.box(-2.5, 2.5, REAR_SIGHT_Y - 1.0, REAR_SIGHT_Y + 3.0, RAIL_TOP + 3.5, SIGHT_LINE_Z - RING_RADIUS + 0.5, RECEIVER)
part.ring("y", (0.0, SIGHT_LINE_Z), APERTURE_RADIUS, RING_RADIUS, REAR_SIGHT_Y, REAR_SIGHT_Y + 2.0, RECEIVER)
for side in (-1.0, 1.0):
    part.prism("y", [(side * 7.0, RAIL_TOP + 3.5), (side * 8.5, RAIL_TOP + 3.5), (side * 8.5, SIGHT_LINE_Z - 4.0),
                     (side * 7.0, SIGHT_LINE_Z - 3.0)], REAR_SIGHT_Y - 4.0, REAR_SIGHT_Y + 6.0, RECEIVER)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
y0, y1 = FRONT_POST_Y
part.box(-9.0, 9.0, 238.0, 256.0, RAIL_TOP, RAIL_TOP + 4.0, RECEIVER)
part.prism("x", [(y0, RAIL_TOP + 3.5), (y1, RAIL_TOP + 3.5), (y1, SIGHT_LINE_Z - 2.0), (y0 + 2.0, SIGHT_LINE_Z),
                 (y0, SIGHT_LINE_Z)], -POST_HALF_WIDTH, POST_HALF_WIDTH, RECEIVER)
part.cylinder("y", 1.3, (0.0, SIGHT_LINE_Z - 1.9), y0 - 0.15, y0 + 0.2, FRONT_DOT, segments=12)
for side in (-1.0, 1.0):
    part.prism("x", [(241.0, RAIL_TOP + 3.5), (253.0, RAIL_TOP + 3.5), (253.0, SIGHT_LINE_Z - 2.0),
                     (249.0, SIGHT_LINE_Z + 2.0), (244.0, SIGHT_LINE_Z + 2.0), (241.0, SIGHT_LINE_Z - 1.0)],
               *sorted((side * 9.0, side * 10.5)), RECEIVER)
part.to_object("IronSightFront", origin=(0.0, 238.0, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z))
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z))
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), scale=kit.scale)

# The magazine: a long straight stick up through the grip, a round showing
# in its lips, ridged near its base for a grip on it; turned onto the grip's slant.
d = MAGAZINE_HALF_DEPTH
part = Part()
part.prism("z", rounded_rect(-10.0, 10.0, -d, d, 2.0, per_corner=2), -MAGAZINE_LENGTH, -3.0, MAG)
part.prism("z", rounded_rect(-6.5, 6.5, -d + 2.0, d - 3.0, 1.5, per_corner=2), -3.0, 0.0, STEEL)
part.cylinder("y", 4.3, (0.0, -0.5), -d + 2.0, 8.0, BRASS)
for i in range(4):
    z = -MAGAZINE_LENGTH + 22.0 + 8.0 * i
    part.box(-10.8, 10.8, -d - 0.8, d + 0.8, z, z + 3.0, MAG)
part.prism("z", rounded_rect(-12.0, 12.0, -d - 2.5, d + 2.5, 3.0, per_corner=3), -MAGAZINE_LENGTH - 6.0,
           -MAGAZINE_LENGTH, OLIVE_DARK)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP), rotation=(MAGAZINE_RAKE, 0.0, 0.0))

kit.finish(ROOT, "hornet")
