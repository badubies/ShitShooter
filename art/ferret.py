"""Builds the Ferret, the machine pistol: an original select-fire pistol, a
grey steel slide on a black polymer frame, a ported compensator on the
muzzle with the front sight on it, a selector switch at the back of the
slide, a rail under the dust cover, and a long 22-round magazine standing
well out of the bottom of the grip. Three-dot irons, sized to look from the
eye as the Maul's do, and a mount on the slide for the reflex and 2x.

Built for the game like the Maul (see pistol.py and gunkit.py): metres,
`size` (0.18 m) long, barrel along -Z in the file, centred.

The nodes the game looks for (see src/gun_model.rs):
- Slide: kicked back by each shot and held back when empty. It carries the
  rear sight, the sight mount and the aim point, so they ride with it.
- IronSightRear (on the slide), IronSightFront (on the compensator, which
  stays put with the barrel), AimPoint, SightMount; MuzzlePoint; Magazine.

Saves art/ferret.blend and exports assets/models/weapons/ferret.glb. Run with:
blender --background --factory-startup --python ferret.py -- <repo root>
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gunkit import Kit, Part, boolean, circle, empty, place_mm, rounded_polygon, rounded_rect  # noqa: E402

ROOT = sys.argv[sys.argv.index("--") + 1]

# Laid out in true millimetres, the slide's rear bottom edge at y = 0, z = 0.
TANG_Y = -8.0
SLIDE_FRONT = 186.0
COMP = (SLIDE_FRONT, SLIDE_FRONT + 38.0)
GRIP_ANGLE = math.radians(17.0)
GRIP_TOP = (29.0, -6.0)
GRIP_SECTIONS = [(2.0, -18.0, 18.0, 11.5, 4.0), (-10.0, -19.0, 19.0, 12.5, 6.5), (-46.0, -19.5, 18.5, 12.8, 7.0),
                 (-74.0, -19.0, 18.0, 12.5, 6.5), (-78.0, -19.5, 18.5, 12.8, 6.5)]


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it, from the
    top of the grip at the back of the frame) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


# On the grip's middle line, just under the slide.
MAGAZINE_TOP = (GRIP_TOP[0] + 2.0 * math.tan(GRIP_ANGLE), GRIP_TOP[1] + 2.0)
MAGAZINE_LENGTH = 142.0
# The back of the magazine's base plate, below the grip and slanting back with
# it, is the rearmost point; the compensator's face the front.
MAGAZINE_FOOT = (-17.5, -MAGAZINE_LENGTH - 7.0)
REAR_Y = min([TANG_Y] + [on_grip(0.0, u, v)[1] for v, back, front, half, radius in GRIP_SECTIONS
                         for u, _ in rounded_rect(back, front, -half, half, radius)]
             + [MAGAZINE_TOP[0] + MAGAZINE_FOOT[0] * math.cos(GRIP_ANGLE) + MAGAZINE_FOOT[1] * math.sin(GRIP_ANGLE)])
LENGTH = 180.0
TRUE_LENGTH = COMP[1] - REAR_Y
kit = Kit("Ferret", LENGTH, TRUE_LENGTH)

SLIDE_HALF_WIDTH = 12.5
SLIDE_TOP = 30.0
BORE_Z = 19.0
SIGHT_LINE_Z = 37.5
REAR_SIGHT_Y = (6.0, 15.0)
FRONT_SIGHT_Y = (COMP[1] - 16.0, COMP[1] - 8.0)
# The Maul's notch and post look the same from the eye: as wide in game
# metres, so wider here at true size than the Maul's by its scale over ours.
MAUL_SCALE = 190.0 / 270.0
NOTCH_HALF_WIDTH = 5.0 * MAUL_SCALE / kit.scale
POST_HALF_WIDTH = 3.1 * MAUL_SCALE / kit.scale
SIGHT_MOUNT_Y = 40.0

SLIDE = kit.material("Slide", (0.2, 0.205, 0.21), roughness=0.35)
FRAME = kit.material("Frame", (0.03, 0.031, 0.034), roughness=0.8)
STIPPLE = kit.material("Stipple", (0.018, 0.018, 0.02), roughness=0.95)
BLACK = kit.material("Black", (0.028, 0.030, 0.033), roughness=0.38)
STEEL = kit.material("Steel", (0.075, 0.076, 0.08), roughness=0.32)
MAG = kit.material("Magazine", (0.04, 0.041, 0.044), roughness=0.7)
BRASS = kit.material("Brass", (0.55, 0.36, 0.09), roughness=0.35)
COPPER = kit.material("Copper", (0.45, 0.16, 0.06), roughness=0.35)
REAR_DOT = kit.material("RearDot", (0.85, 0.85, 0.8), roughness=0.4, emission=(0.85, 0.85, 0.8), strength=0.4)
FRONT_DOT = kit.material("FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)

# The slide: squared, its top edges bevelled, serrations at the back and the
# front, a row of lightening cuts along its top, the ejection port on the
# right, and the selector switch at its back on the left.
SF = SLIDE_FRONT
w = SLIDE_HALF_WIDTH
part = Part()
part.prism("y", [(-w, 0.0), (w, 0.0), (w, SLIDE_TOP - 5.0), (w - 4.0, SLIDE_TOP), (-w + 4.0, SLIDE_TOP),
                 (-w, SLIDE_TOP - 5.0)], 0.0, SF, SLIDE)
slide = part.to_object("Slide")
part = Part()
for side in (-1.0, 1.0):
    for y0, count in ((4.0, 7), (SF - 30.0, 5)):
        for i in range(count):
            y = y0 + i * 4.2
            part.box(*sorted((side * (w - 1.5), side * (w + 1.5))), y, y + 1.8, 4.0, SLIDE_TOP - 6.0, SLIDE)
for i in range(4):
    y = 120.0 + i * 14.0
    part.prism("z", rounded_rect(-4.0, 4.0, y, y + 9.0, 3.0), SLIDE_TOP - 4.0, SLIDE_TOP + 1.0, SLIDE)
part.box(-1.0, w + 2.0, 64.0, 112.0, 9.0, 27.0, SLIDE)
part.cylinder("y", 6.5, (0.0, BORE_Z), SF - 8.0, SF + 2.0, SLIDE, segments=20)
boolean(slide, part.to_object("SlideCuts"))
part = Part()
part.box(-w - 4.0, -w + 1.0, 2.0, 16.0, 8.0, 18.0, BLACK)
part.cylinder("x", 3.0, (9.0, 13.0), -w - 6.0, -w - 3.0, STEEL, segments=10)
part.to_object("Selector", parent=slide)

# The rear sight on the slide; the front on the compensator.
part = Part()
y0, y1 = REAR_SIGHT_Y
n, top = NOTCH_HALF_WIDTH, SIGHT_LINE_Z
right = [(9.0, SLIDE_TOP - 0.5), (8.8, top - 1.5), (8.0, top), (n, top), (n, top - 3.5)]
part.prism("y", right + [(-x, z) for x, z in reversed(right)], y0, y1, BLACK)
for x in (-(n + 1.9), n + 1.9):
    part.cylinder("y", 1.2, (x, top - 2.0), y0 - 0.15, y0 + 0.2, REAR_DOT, segments=12)
part.to_object("IronSightRear", origin=(0.0, y0, SLIDE_TOP), parent=slide)
empty("AimPoint", (0.0, REAR_SIGHT_Y[0], SIGHT_LINE_Z), slide)
empty("SightMount", (0.0, SIGHT_MOUNT_Y, SLIDE_TOP), slide, scale=kit.scale)

# The barrel: its hood through the port, its muzzle into the compensator,
# which is ported along its top and carries the front sight.
part = Part()
part.box(-7.0, 7.0, 62.0, 114.0, BORE_Z - 7.0, BORE_Z + 7.0, STEEL)
part.tube(6.5, 4.6, 100.0, COMP[0] + 4.0, 20.0, BORE_Z, STEEL, segments=20)
part.to_object("Barrel")
part = Part()
part.prism("y", rounded_rect(-w, w, -1.0, SLIDE_TOP - 1.0, 4.0), *COMP, BLACK)
comp = part.to_object("Compensator")
part = Part()
part.cylinder("y", 5.0, (0.0, BORE_Z), COMP[0] - 1.0, COMP[1] + 1.0, BLACK, segments=16)
for i in range(3):
    y = COMP[0] + 6.0 + 8.0 * i
    part.box(-5.0, 5.0, y, y + 4.0, BORE_Z, SLIDE_TOP, BLACK)
boolean(comp, part.to_object("CompensatorPorts"))
part = Part()
y0, y1 = FRONT_SIGHT_Y
part.prism("x", [(y0, SLIDE_TOP - 1.5), (y1, SLIDE_TOP - 1.5), (y1, SIGHT_LINE_Z - 3.0), (y1 - 2.5, SIGHT_LINE_Z),
                 (y0, SIGHT_LINE_Z)], -POST_HALF_WIDTH, POST_HALF_WIDTH, BLACK)
part.cylinder("y", 1.5, (0.0, SIGHT_LINE_Z - 2.0), y0 - 0.15, y0 + 0.2, FRONT_DOT, segments=12)
part.to_object("IronSightFront", origin=(0.0, y0, SLIDE_TOP))
empty("MuzzlePoint", (0.0, COMP[1], BORE_Z))

# The frame: the dust cover with a rail under it, the trigger guard, the
# beavertail, and the grip with stippled panels, flared at its foot to take
# the long magazine.
part = Part()
part.prism("x", rounded_polygon([(TANG_Y, -2.0), (TANG_Y, 1.0), (SF - 4.0, 1.0), (SF - 4.0, -14.0),
                                 (86.0, -14.0), (70.0, -10.0), (28.0, -10.0), (8.0, -12.0), (-4.0, -8.0)], 2.0,
                                per_corner=2), -11.5, 11.5, FRAME)
for i in range(3):
    y = 118.0 + i * 16.0
    part.box(-8.0, 8.0, y, y + 7.0, -17.0, -13.0, FRAME)
part.band([(86.0, -13.0), (88.0, -26.0), (82.0, -36.0), (66.0, -38.0), (50.0, -32.0), (40.0, -18.0)], 6.0, -5.5,
          5.5, FRAME)
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in GRIP_SECTIONS], FRAME)
part.to_object("Frame")
part = Part()
for side in (-1.0, 1.0):
    part.prism("x", [on_grip(0.0, u, v)[1:] for u, v in ((-15.0, -14.0), (15.0, -14.0), (15.0, -68.0), (-15.0, -68.0))],
               *sorted((side * 12.4, side * 13.4)), STIPPLE)
part.to_object("GripPanels")
part = Part()
part.band([(62.0, -10.0), (61.4, -16.0), (62.2, -22.0), (64.0, -26.0)], 4.0, -3.0, 3.0, STEEL)
part.to_object("Trigger", origin=(0.0, 62.0, -10.0))

# The magazine, along its own axes (down the grip is -Z) and turned onto the
# grip's slant: long, its lower half out of the grip and ribbed, a round in
# its lips and a thick base plate.
part = Part()
part.prism("z", rounded_rect(-9.0, 9.0, -16.0, 16.0, 2.5, per_corner=3), -MAGAZINE_LENGTH, -4.0, MAG)
part.prism("z", rounded_rect(-7.0, 7.0, -16.0, 14.0, 2.0, per_corner=3), -4.0, 0.0, STEEL)
for i in range(4):
    z = -MAGAZINE_LENGTH + 16.0 + 10.0 * i
    part.prism("z", rounded_rect(-9.6, 9.6, -16.6, 16.6, 2.8, per_corner=3), z, z + 3.0, MAG)
part.cylinder("y", 4.8, (0.0, -0.5), -16.0, 4.0, BRASS, segments=16)
part.prism("y", circle((0.0, -0.5), 4.5, 16), 4.0, 10.0, COPPER)
part.prism("z", rounded_rect(-11.0, 11.0, MAGAZINE_FOOT[0], -MAGAZINE_FOOT[0], 3.0, per_corner=3), MAGAZINE_FOOT[1],
           -MAGAZINE_LENGTH, BLACK)
magazine = part.to_object("Magazine")
place_mm(magazine, (0.0, *MAGAZINE_TOP), rotation=(-GRIP_ANGLE, 0.0, 0.0))

kit.finish(ROOT, "ferret")
