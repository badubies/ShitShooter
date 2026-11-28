"""Builds the LMG: an original belt-fed light machine gun. A tall black
receiver under a hinged feed cover, one top rail along the cover and a
square vented handguard, a 100-round polymer ammo box under the receiver
with the belt running up out of it into the feed port on the left, a heavy
barrel with a gas block, a folded carry handle and a folded bipod, a
four-prong flash hider, a pistol grip and a solid stock with a cheek piece.
Backup irons on the rail (a ring at the back, a post with an orange dot
between guard ears at the front), and a mount on the rail for the reflex,
2x and 3x.

Built for the game, so it is placed in the hand as it is, with no turning or
scaling in code:
- Metres. X is right, Y forward along the barrel, Z up. It is exported Y-up,
  so in the file the barrel points along -Z and up is +Y, as the game holds it.
- Its length is the LMG's `size` in src/weapons.rs (0.39 m), and its origin
  is the middle of its bounding box.
- It is designed at true size (`TRUE_LENGTH`) and shrunk by `SCALE` to that
  length, and its `SightMount` is scaled by `SCALE` too, so a sight (built
  in true metres) keeps its true size next to the gun (see PLAN.md, Round 4).
- The sights sit forward on the rail, as on the DMR, so aimed, the eye is
  over the back of the receiver and the stock is behind it, out of view.

The nodes the game looks for (see src/gun_model.rs):
- Bolt: kicked back by each shot, held back when empty and drawn back to
  cock the gun at the end of a reload. It shows through the ejection port
  on the right and carries the charging handle, which sticks out of a slot
  on the left, the side seen from the hip, under the feed port.
- IronSightRear, IronSightFront: hidden when a sight is mounted.
- AimPoint: the middle of the rear aperture, on the line over the front
  post, which aiming puts on the crosshair.
- MuzzlePoint: the middle of the muzzle, where the tracers start.
- SightMount: where a sight's base goes, on the rail. The sights face +Y,
  as the gun does, so they go on as they are.
- Magazine: the ammo box with the end of the belt, which drops with it. Its
  origin is the middle of the box's top.
- Trigger, Selector, FeedCover, CarryHandle and Bipod pivot about their
  origins for animations to come.

Saves art/lmg.blend and exports assets/models/weapons/lmg.glb. Run with:
blender --background --factory-startup --python lmg.py -- <repo root>
"""
import math
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = sys.argv[sys.argv.index("--") + 1]

# The LMG's length in src/weapons.rs, in millimetres: how long the game holds it.
LENGTH = 390.0
# How long it is at true size, which it is laid out at; everything is shrunk
# by `SCALE` to `LENGTH`, sights on its mount included.
TRUE_LENGTH = 1060.0
SCALE = LENGTH / TRUE_LENGTH
# Laid out in true millimetres: y = 0 at the rear of the receiver, which
# sits on the lower at z = `JOINT_Z`. Every vertex and position is turned
# into game metres with `MM` as it is made, and the whole gun is centred on
# its origin at the end.
MM = 0.001 * SCALE
# The butt pad is the rearmost point, the flash hider's prongs the front.
REAR_Y = -260.0
MUZZLE_Y = REAR_Y + TRUE_LENGTH
JOINT_Z = 12.0
# The receiver's body ends at `COVER_Z`, and the feed cover over it at `UPPER_TOP`.
COVER_Z = 48.0
UPPER_TOP = 60.0
UPPER_FRONT = 250.0
UPPER_HALF_WIDTH = 20.0
LOWER_HALF_WIDTH = 16.0
HANDGUARD_FRONT = 520.0
HANDGUARD_HALF_WIDTH = 22.0
HANDGUARD_BOTTOM = 4.0
RAIL_TOP = 67.0
BORE_Z = 32.0
# The bolt's face, closed, and the chamber in front of it.
BOLT_FACE_Y = 225.0
# The line aimed along: the middle of the rear aperture and the top of the
# post. The sights are forward on the rail, as on the DMR, and sized as its
# are: the aperture about 2.4 degrees across, the post about 0.8 degrees
# wide, the guard ears hidden behind the ring.
SIGHT_LINE_Z = RAIL_TOP + 23.0
REAR_SIGHT_Y = 190.0
FRONT_SIGHT_Y = 494.0
FRONT_POST_Y = (FRONT_SIGHT_Y + 9.0, FRONT_SIGHT_Y + 14.0)
APERTURE_RADIUS = 4.4
RING_RADIUS = 5.8
POST_HALF_WIDTH = 3.9
EARS_X = (12.5, 14.5)
# Where a sight's base is centred, on the rail.
SIGHT_MOUNT_Y = 185.0
# The grip slants back by this much from the top of its front edge. The
# trigger hangs in front of it, and the guard's front is just behind the box.
GRIP_ANGLE = math.radians(20.0)
LOWER_BOTTOM = -8.0
GRIP_TOP = (78.0, LOWER_BOTTOM)
TRIGGER_Y = 106.0
GUARD_FRONT = 132.0
# The ammo box: the middle of its top, under the lower, its half length
# along the gun, half its width and its depth.
BOX_TOP = (190.0, LOWER_BOTTOM)
BOX_HALF_LENGTH = 55.0
BOX_HALF_WIDTH = 28.0
BOX_DEPTH = 105.0
# The feed port on the left of the receiver, which the belt goes into.
FEED_PORT_Y = (134.0, 192.0)
FEED_PORT_Z = (31.0, 46.0)
# How far the bolt goes back (BOLT_TRAVEL in src/player.rs), which the
# charging handle's slot must leave room for.
BOLT_TRAVEL = 0.14 * TRUE_LENGTH
# The stock, from the end plate to the butt: its comb straight, a little
# under the top of the receiver. The bolt goes back into it.
STOCK_FRONT = -2.0
STOCK_BACK = REAR_Y + 12.0
COMB_Z = 50.0
STOCK_HALF_WIDTH = 18.0


def material(name, linear, roughness=0.5, emission=None, strength=1.0):
    """Plain, not metallic, like the other weapons (colours are linear)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*linear, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = roughness
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    mat.diffuse_color = (*linear, 1.0)
    return mat


bpy.ops.wm.read_factory_settings(use_empty=True)
RECEIVER = material("LMG_Receiver", (0.028, 0.030, 0.033), roughness=0.4)
POLYMER = material("LMG_Polymer", (0.05, 0.051, 0.055), roughness=0.8)
BOX = material("LMG_Box", (0.042, 0.044, 0.047), roughness=0.75)
RUBBER = material("LMG_Rubber", (0.018, 0.018, 0.019), roughness=0.95)
STEEL = material("LMG_Steel", (0.075, 0.076, 0.08), roughness=0.32)
BRASS = material("LMG_Brass", (0.55, 0.36, 0.09), roughness=0.35)
COPPER = material("LMG_Copper", (0.45, 0.16, 0.06), roughness=0.35)
FRONT_DOT = material("LMG_FrontDot", (1.0, 0.32, 0.02), roughness=0.4, emission=(1.0, 0.32, 0.02), strength=1.5)

COLLECTION = bpy.data.collections.new("LMG")
bpy.context.scene.collection.children.link(COLLECTION)


def to_3d(axis, point, along):
    """A point of a flat shape across `axis`, `along` it."""
    a, b = point
    return {"x": (along, a, b), "y": (a, along, b), "z": (a, b, along)}[axis]


class Part:
    """The mesh of one object, built in the layout's millimetres."""

    def __init__(self):
        self.bm = bmesh.new()
        self.materials = []

    def index(self, mat):
        if mat not in self.materials:
            self.materials.append(mat)
        return self.materials.index(mat)

    def vert(self, point):
        return self.bm.verts.new(Vector(point) * MM)

    def closed(self, faces, mat, smooth=False):
        index = self.index(mat)
        for face in faces:
            face.material_index = index
            face.smooth = smooth
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)

    def prism(self, axis, points, a0, a1, mat):
        """A flat shape across `axis` (its other two axes in order), from `a0` to `a1` along it."""
        low = [self.vert(to_3d(axis, p, a0)) for p in points]
        high = [self.vert(to_3d(axis, p, a1)) for p in points]
        faces = [self.bm.faces.new(low[::-1]), self.bm.faces.new(high)]
        n = len(points)
        for i in range(n):
            j = (i + 1) % n
            faces.append(self.bm.faces.new((low[i], low[j], high[j], high[i])))
        self.closed(faces, mat)

    def box(self, x0, x1, y0, y1, z0, z1, mat):
        self.prism("z", [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1, mat)

    def cylinder(self, axis, radius, centre, a0, a1, mat, segments=16):
        self.prism(axis, circle(centre, radius, segments), a0, a1, mat)

    def band(self, points, thickness, x0, x1, mat):
        """A bar `thickness` thick along a line of (y, z) points, from `x0` to `x1` across."""
        self.prism("x", offset(points, thickness / 2) + offset(points, -thickness / 2)[::-1], x0, x1, mat)

    def loft(self, rings, mat, smooth=True):
        """A solid through rings of 3D points (all of one count), capped at both ends."""
        rings = [[self.vert(p) for p in ring] for ring in rings]
        n = len(rings[0])
        faces = [self.bm.faces.new(rings[0][::-1]), self.bm.faces.new(rings[-1])]
        for a, b in zip(rings, rings[1:]):
            for i in range(n):
                j = (i + 1) % n
                faces.append(self.bm.faces.new((a[i], a[j], b[j], b[i])))
        self.closed(faces, mat)
        for face in faces[2:]:
            face.smooth = smooth

    def tube(self, radius, bore, y0, y1, depth, z, mat, segments=20):
        """The barrel: solid at `y0`, open at `y1`, its bore `depth` deep."""
        rim = lambda r, y: [self.vert((x, y, zz)) for x, zz in circle((0.0, z), r, segments)]
        back, front, mouth, bottom = rim(radius, y0), rim(radius, y1), rim(bore, y1), rim(bore, y1 - depth)
        faces = [self.bm.faces.new(back[::-1]), self.bm.faces.new(bottom[::-1])]
        for i in range(segments):
            j = (i + 1) % segments
            faces.append(self.bm.faces.new((back[i], back[j], front[j], front[i])))
            faces.append(self.bm.faces.new((front[i], front[j], mouth[j], mouth[i])))
            faces.append(self.bm.faces.new((mouth[i], mouth[j], bottom[j], bottom[i])))
        index = self.index(mat)
        for face in faces:
            face.material_index = index
        # A closed solid with the bore sunk into it, so this turns the bore's walls inwards.
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)

    def to_object(self, name, origin=(0.0, 0.0, 0.0), parent=None, rotation=(0.0, 0.0, 0.0)):
        """An object of this mesh whose origin is at `origin` (layout millimetres),
        turned by `rotation` round it. The mesh is given in the turned frame."""
        origin = Vector(origin) * MM
        bmesh.ops.translate(self.bm, verts=self.bm.verts, vec=-origin)
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.materials:
            mesh.materials.append(mat)
        obj = bpy.data.objects.new(name, mesh)
        COLLECTION.objects.link(obj)
        place(obj, origin, parent, rotation)
        return obj


def place(obj, origin, parent, rotation):
    """Puts `obj` at `origin` (metres, in the layout), under `parent` if any."""
    obj.rotation_euler = rotation
    if parent:
        obj.parent = parent
        obj.location = origin - parent.location
    else:
        obj.location = origin


def empty(name, at, parent, rotation=(0.0, 0.0, 0.0), scale=1.0):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_size = 0.006
    COLLECTION.objects.link(obj)
    place(obj, Vector(at) * MM, parent, rotation)
    obj.scale = (scale, scale, scale)
    return obj


def circle(centre, radius, segments):
    return [(centre[0] + radius * math.cos(i * math.tau / segments), centre[1] + radius * math.sin(i * math.tau / segments))
            for i in range(segments)]


def offset(points, distance):
    """A line of 2D points moved sideways by `distance` (to the left going along it), mitred at the joints."""
    out = []
    for i, (px, py) in enumerate(points):
        normals = []
        segs = []
        if i > 0:
            segs.append((points[i - 1], points[i]))
        if i + 1 < len(points):
            segs.append((points[i], points[i + 1]))
        for (ax, ay), (bx, by) in segs:
            length = math.hypot(bx - ax, by - ay)
            normals.append((-(by - ay) / length, (bx - ax) / length))
        nx, ny = sum(n[0] for n in normals), sum(n[1] for n in normals)
        length = math.hypot(nx, ny)
        nx, ny = nx / length, ny / length
        miter = nx * normals[0][0] + ny * normals[0][1]
        out.append((px + nx * distance / miter, py + ny * distance / miter))
    return out


def rounded_rect(a0, a1, b0, b1, radius, per_corner=4):
    """A rectangle with rounded corners, as (a, b) points going round anticlockwise."""
    centres = [(a1 - radius, b0 + radius, -90), (a1 - radius, b1 - radius, 0), (a0 + radius, b1 - radius, 90),
               (a0 + radius, b0 + radius, 180)]
    points = []
    for ca, cb, start in centres:
        for k in range(per_corner + 1):
            angle = math.radians(start + 90 * k / per_corner)
            points.append((ca + radius * math.cos(angle), cb + radius * math.sin(angle)))
    return points


def rounded_polygon(corners, radius, per_corner=4):
    """A polygon with each corner rounded off `radius` along each side of it."""
    points = []
    for i, (px, py) in enumerate(corners):
        ends = []
        for qx, qy in (corners[i - 1], corners[(i + 1) % len(corners)]):
            length = math.hypot(qx - px, qy - py)
            r = min(radius, length / 2.0)
            ends.append((px + (qx - px) * r / length, py + (qy - py) * r / length))
        (ax, ay), (bx, by) = ends
        for k in range(per_corner + 1):
            s = k / per_corner
            points.append(((1 - s) ** 2 * ax + 2 * (1 - s) * s * px + s * s * bx,
                           (1 - s) ** 2 * ay + 2 * (1 - s) * s * py + s * s * by))
    return points


def on_grip(x, u, v):
    """From the grip's own axes (u forward across it, v up along it, both from
    the top of the grip) to the layout."""
    s, c = math.sin(GRIP_ANGLE), math.cos(GRIP_ANGLE)
    return (x, GRIP_TOP[0] + u * c + v * s, GRIP_TOP[1] - u * s + v * c)


def bake(obj):
    """Applies its modifiers to its mesh."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
    old = obj.data
    obj.modifiers.clear()
    obj.data = mesh
    mesh.name = obj.name
    bpy.data.meshes.remove(old)


def boolean(obj, cutter, operation, overlapping=False):
    """`overlapping` for a cutter made of solids that cross each other."""
    modifier = obj.modifiers.new(cutter.name, "BOOLEAN")
    modifier.object = cutter
    modifier.operation = operation
    modifier.solver = "EXACT"
    modifier.use_self = overlapping
    bake(obj)
    bpy.data.objects.remove(cutter)


def along(y, points):
    """The z of a line through (y, z) `points` (going back), at `y`."""
    for (y0, z0), (y1, z1) in zip(points, points[1:]):
        if y1 <= y <= y0:
            return z0 + (z1 - z0) * (y - y0) / (y1 - y0)
    return points[0][1] if y > points[0][0] else points[-1][1]


def spaced(points, step):
    """Points every `step` along a line of 2D points, from its start."""
    out = [points[0]]
    left = step
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        length = math.hypot(bx - ax, by - ay)
        at = left
        while at <= length:
            out.append((ax + (bx - ax) * at / length, ay + (by - ay) * at / length))
            at += step
        left = at - length
    return out


w = UPPER_HALF_WIDTH

# The receiver: a tall box of stamped steel, riveted along both sides; the
# ejection port on the right, the feed port on the left with the feed tray's
# lip in it, and the charging handle's slot under the feed port.
part = Part()
part.prism("y", [(-w, JOINT_Z), (w, JOINT_Z), (w, COVER_Z), (-w, COVER_Z)], 0.0, UPPER_FRONT, RECEIVER)
upper = part.to_object("Upper")
handle_y = BOLT_FACE_Y - 16.0
slot_back = handle_y - BOLT_TRAVEL - 3.0
part = Part()
part.box(0.0, w + 1.0, 160.0, BOLT_FACE_Y - 4.0, 22.0, 42.0, RECEIVER)
part.box(-w - 1.0, -w + 6.0, slot_back, handle_y + 9.0, 18.0, 25.0, RECEIVER)
part.box(-w - 1.0, -w + 6.0, *FEED_PORT_Y, *FEED_PORT_Z, RECEIVER)
boolean(upper, part.to_object("UpperCuts"), "DIFFERENCE")
part = Part()
part.box(-w + 3.5, -w + 6.5, FEED_PORT_Y[0], FEED_PORT_Y[1], FEED_PORT_Z[0], FEED_PORT_Z[0] + 3.0, STEEL)
for side in (-1.0, 1.0):
    for z in (JOINT_Z + 4.5, COVER_Z - 4.5):
        y = 14.0
        while y < UPPER_FRONT - 8.0:
            # Clear of the feed port and the slot on the left, the
            # ejection port on the right.
            high = z > 30.0
            if side < 0:
                clear = not (FEED_PORT_Y[0] - 4.0 < y < FEED_PORT_Y[1] + 4.0) if high else \
                    not (slot_back - 4.0 < y < handle_y + 13.0)
            else:
                clear = not (high and 156.0 < y)
            if clear:
                part.cylinder("x", 2.2, (y, z), *sorted((side * (w - 0.5), side * (w + 0.9))), STEEL, segments=10)
            y += 26.0
part.to_object("Rivets")

# The feed cover over the top of the receiver, a little wider than it so
# the seam shows: hinged at the front, held by a latch at the back.
part = Part()
cw = w + 0.8
part.prism("y", [(-cw, COVER_Z - 1.0), (cw, COVER_Z - 1.0), (cw, UPPER_TOP - 4.0), (cw - 4.0, UPPER_TOP),
                 (-cw + 4.0, UPPER_TOP), (-cw, UPPER_TOP - 4.0)], 2.0, UPPER_FRONT - 6.0, RECEIVER)
for side in (-1.0, 1.0):
    part.box(*sorted((side * (cw - 0.2), side * (cw + 0.8))), 30.0, 120.0, COVER_Z + 2.0, COVER_Z + 7.0, RECEIVER)
part.box(-9.0, 9.0, -4.0, 4.0, COVER_Z + 1.0, UPPER_TOP - 2.0, STEEL)
part.cylinder("x", 4.0, (UPPER_FRONT - 4.0, UPPER_TOP - 4.5), -cw, cw, STEEL, segments=14)
part.to_object("FeedCover", origin=(0.0, UPPER_FRONT - 4.0, UPPER_TOP - 4.5))

# The handguard: square with rounded corners about the barrel and gas tube,
# two rows of vents along each side and one along the bottom.
hw = HANDGUARD_HALF_WIDTH
part = Part()
part.prism("y", rounded_rect(-hw, hw, HANDGUARD_BOTTOM, UPPER_TOP, 7.0), UPPER_FRONT, HANDGUARD_FRONT, POLYMER)
handguard = part.to_object("Handguard")
part = Part()
for i in range(6):
    y0 = 266.0 + 41.0 * i
    for side in (-1.0, 1.0):
        for z0 in (15.0, 34.0):
            part.prism("x", rounded_rect(y0, y0 + 30.0, z0, z0 + 9.0, 4.0), *sorted((side * (hw - 4.0), side * (hw + 3.0))),
                       POLYMER)
    part.prism("z", rounded_rect(-5.0, 5.0, y0 + 3.0, y0 + 27.0, 3.5), HANDGUARD_BOTTOM - 1.0, HANDGUARD_BOTTOM + 6.0,
               POLYMER)
boolean(handguard, part.to_object("HandguardVents"), "DIFFERENCE")

# The rail along the top of both: a core with cross ridges, the sights'
# clamps' width.
part = Part()
top = UPPER_TOP
part.box(-7.0, 7.0, 4.0, HANDGUARD_FRONT - 2.0, top - 0.5, RAIL_TOP - 1.0, RECEIVER)
ridge = [(-8.0, top - 0.5), (8.0, top - 0.5), (8.0, top + 2.0), (10.5, top + 4.5), (10.5, top + 5.5), (9.0, RAIL_TOP),
         (-9.0, RAIL_TOP), (-10.5, top + 5.5), (-10.5, top + 4.5), (-8.0, top + 2.0)]
y = 4.0
while y + 5.2 <= HANDGUARD_FRONT - 2.0:
    part.prism("y", ridge, y, y + 5.2, RECEIVER)
    y += 10.0
part.to_object("Rail")

# The end plate on the back of the receiver, which the stock is fixed to.
part = Part()
part.box(-w, w, -2.0, 0.0, -2.0, COVER_Z - 2.0, RECEIVER)
part.to_object("EndPlate")

# The stock, from the end plate to the butt: its comb straight, its
# underside sweeping down to the toe, narrower along the comb than below.
# On each side a sculpted pocket, a ribbed panel and a sling socket at the
# front; a sling slot through the toe; an adjustable cheek piece on the comb,
# its knob on the right; a spacer and a ribbed rubber butt pad.
BOTTOM = [(STOCK_FRONT, -6.0), (-30.0, -18.0), (-70.0, -40.0), (-130.0, -56.0), (-200.0, -68.0), (STOCK_BACK, -78.0)]


def stock_bottom(y):
    return along(y, BOTTOM)


def stock_section(y):
    """The stock across, at `y`: a little narrower along the comb."""
    top, bottom, half, comb = COMB_Z, stock_bottom(y), STOCK_HALF_WIDTH, 12.0
    right = [(half - 5.0, bottom), (half - 1.5, bottom + 1.5), (half, bottom + 5.0), (half, top - 9.0),
             (half - 1.5, top - 4.0), (comb + 1.0, top - 0.8), (comb - 2.0, top)]
    return [(x, y, z) for x, z in right + [(-x, z) for x, z in reversed(right)]]


stations = [STOCK_FRONT, -10.0, -20.0, -30.0, -45.0, -58.0, -70.0, -90.0, -110.0, -130.0, -165.0, -200.0, -230.0,
            STOCK_BACK]
part = Part()
part.loft([stock_section(y) for y in stations], POLYMER)
stock = part.to_object("Stock")
h = STOCK_HALF_WIDTH
part = Part()
pocket = [(-40.0, stock_bottom(-40.0) + 9.0), (-40.0, COMB_Z - 12.0), (-122.0, COMB_Z - 12.0),
          (-122.0, stock_bottom(-122.0) + 9.0)]
for side in (-1.0, 1.0):
    part.prism("x", rounded_polygon(pocket, 8.0), *sorted((side * (h - 2.5), side * (h + 3.0))), POLYMER)
    for i in range(6):
        z = COMB_Z - 18.0 - 6.0 * i
        part.prism("x", rounded_rect(-222.0, -150.0, z - 2.2, z, 1.0, per_corner=2),
                   *sorted((side * (h - 0.9), side * (h + 3.0))), POLYMER)
slot = [(-212.0, stock_bottom(-212.0) + 5.0), (-212.0, stock_bottom(-212.0) + 11.0),
        (-238.0, stock_bottom(-238.0) + 11.0), (-238.0, stock_bottom(-238.0) + 5.0)]
part.prism("x", rounded_polygon(slot, 3.0), -h - 3.0, h + 3.0, POLYMER)
boolean(stock, part.to_object("StockCuts"), "DIFFERENCE")

part = Part()
for side in (-1.0, 1.0):
    part.cylinder("x", 5.0, (-26.0, COMB_Z - 22.0), *sorted((side * (h - 1.0), side * (h + 1.2))), STEEL, segments=16)
    part.cylinder("x", 2.8, (-26.0, COMB_Z - 22.0), *sorted((side * (h + 1.1), side * (h + 1.4))), RUBBER, segments=12)
# The cheek piece: a block on the comb, a dark seam under it, a rubber pad
# on top, and its knob on the right.
piece = [(-60.0, COMB_Z - 1.0), (-60.0, COMB_Z + 4.0), (-78.0, COMB_Z + 12.0), (-215.0, COMB_Z + 12.0),
         (-215.0, COMB_Z - 1.0)]
part.prism("x", rounded_polygon(piece, 4.0, per_corner=3), -13.0, 13.0, POLYMER)
part.box(-13.4, 13.4, -212.0, -63.0, COMB_Z - 0.2, COMB_Z + 1.0, RUBBER)
part.prism("y", rounded_rect(-11.0, 11.0, COMB_Z + 11.0, COMB_Z + 13.5, 1.5, per_corner=2), -206.0, -86.0, RUBBER)
part.cylinder("x", 7.5, (-140.0, COMB_Z - 8.0), h - 1.0, h + 6.0, RUBBER, segments=18)
part.cylinder("x", 5.5, (-140.0, COMB_Z - 8.0), h + 5.5, h + 7.0, STEEL, segments=18)
part.to_object("StockFittings")

part = Part()
part.prism("y", rounded_rect(-h - 0.5, h + 0.5, -80.0, COMB_Z + 1.0, 5.0), STOCK_BACK - 4.0, STOCK_BACK + 0.5, RECEIVER)
part.to_object("ButtSpacer")
part = Part()
part.prism("y", rounded_rect(-h - 0.5, h + 0.5, -80.0, COMB_Z + 1.0, 5.0), REAR_Y, STOCK_BACK - 3.5, RUBBER)
pad = part.to_object("ButtPad")
part = Part()
for i in range(14):
    z = -74.0 + 8.5 * i
    part.box(-24.0, 24.0, REAR_Y - 1.0, REAR_Y + 1.6, z, z + 3.0, RUBBER)
boolean(pad, part.to_object("ButtPadGrooves"), "DIFFERENCE")

# The bolt, with the extractor on its right; through the port it shows, and
# when it is back the chamber does. The charging handle rides on it, out
# through the slot on the left, its knob grooved for the fingers.
part = Part()
part.box(-8.5, 8.5, BOLT_FACE_Y - BOLT_TRAVEL + 2.0, BOLT_FACE_Y, 21.0, 42.0, STEEL)
part.box(8.5, 9.3, BOLT_FACE_Y - 10.0, BOLT_FACE_Y, 29.0, 34.0, STEEL)
bolt = part.to_object("Bolt", origin=(0.0, BOLT_FACE_Y, BORE_Z))
part = Part()
part.box(-w - 1.5, -8.5, handle_y, handle_y + 6.0, 19.0, 24.0, STEEL)
part.prism("z", rounded_rect(-w - 14.0, -w - 1.5, handle_y - 5.0, handle_y + 10.0, 3.0, per_corner=3), 17.0, 26.0,
           RECEIVER)
for i in range(4):
    part.box(-w - 14.4, -w - 13.6, handle_y - 2.5 + i * 3.6, handle_y - 1.0 + i * 3.6, 17.5, 25.5, RUBBER)
part.to_object("ChargingHandle", origin=(-w, handle_y + 3.0, 21.5), parent=bolt)

# The heavy barrel, from the chamber to the flash hider, and the gas tube
# under it to the gas block, which has its regulator on the right.
part = Part()
part.box(-8.0, 8.0, 200.0, BOLT_FACE_Y + 4.0, 21.0, 43.0, STEEL)
part.tube(12.0, 4.0, BOLT_FACE_Y, MUZZLE_Y - 60.0, 20.0, BORE_Z, STEEL)
part.cylinder("y", 5.0, (0.0, BORE_Z - 21.0), UPPER_FRONT, 530.0, STEEL, segments=14)
part.to_object("Barrel")
part = Part()
part.prism("y", rounded_rect(-13.0, 13.0, BORE_Z - 29.0, BORE_Z + 13.0, 4.0), 528.0, 560.0, STEEL)
part.cylinder("x", 6.0, (544.0, BORE_Z - 21.0), 12.5, 17.0, STEEL, segments=16)
part.box(15.0, 17.5, 541.0, 547.0, BORE_Z - 36.0, BORE_Z - 21.0, STEEL)
part.to_object("GasBlock")

# The flash hider: a hex for the wrench, then four prongs round the bore.
part = Part()
part.prism("y", circle((0.0, BORE_Z), 13.0, 6), MUZZLE_Y - 62.0, MUZZLE_Y - 52.0, STEEL)
part.to_object("FlashHiderNut")
part = Part()
part.prism("y", circle((0.0, BORE_Z), 11.0, 24), MUZZLE_Y - 52.0, MUZZLE_Y, STEEL)
hider = part.to_object("FlashHider")
part = Part()
part.cylinder("y", 5.5, (0.0, BORE_Z), MUZZLE_Y - 58.0, MUZZLE_Y + 1.0, STEEL, segments=16)
part.box(-20.0, 20.0, MUZZLE_Y - 36.0, MUZZLE_Y + 1.0, BORE_Z - 2.0, BORE_Z + 2.0, STEEL)
part.box(-2.0, 2.0, MUZZLE_Y - 36.0, MUZZLE_Y + 1.0, BORE_Z - 20.0, BORE_Z + 20.0, STEEL)
boolean(hider, part.to_object("FlashHiderSlots"), "DIFFERENCE", overlapping=True)

# The carry handle, folded down along the left of the barrel: a clamp round
# the barrel with the pivot on its left, two arms and the bar between them in
# a rubber sleeve.
part = Part()
part.cylinder("y", 15.0, (0.0, BORE_Z), 568.0, 588.0, STEEL, segments=24)
part.box(-22.0, -13.0, 570.0, 586.0, BORE_Z - 6.0, BORE_Z + 6.0, STEEL)
for y0 in (572.0, 684.0):
    part.box(-31.0, -12.0, y0, y0 + 8.0, BORE_Z - 4.0, BORE_Z + 4.0, STEEL)
part.cylinder("y", 4.5, (-27.0, BORE_Z), 572.0, 692.0, STEEL, segments=14)
part.cylinder("y", 6.0, (-27.0, BORE_Z), 592.0, 672.0, RUBBER, segments=16)
part.to_object("CarryHandle", origin=(-18.0, 578.0, BORE_Z))

# The bipod, folded forward under the barrel: its clamp and pivot, and two
# legs (an outer tube, the inner leg out of it, a rubber foot).
part = Part()
part.prism("y", rounded_rect(-12.0, 12.0, BORE_Z - 26.0, BORE_Z - 9.0, 3.0), 600.0, 622.0, STEEL)
part.cylinder("x", 5.0, (611.0, 4.0), -14.0, 14.0, STEEL, segments=14)
for x in (-8.0, 8.0):
    part.cylinder("y", 4.8, (x, 0.0), 611.0, 735.0, STEEL, segments=14)
    part.cylinder("y", 3.4, (x, 0.0), 735.0, 768.0, STEEL, segments=12)
    part.box(x - 4.5, x + 4.5, 766.0, 780.0, -6.0, 6.0, RUBBER)
part.to_object("Bipod", origin=(0.0, 611.0, 4.0))

# The iron sights on the rail. The rear: an aperture ring on a thin stem,
# with low wings either side; the front: a post with an orange dot, between
# two guard ears that hide behind the ring when aiming.
part = Part()
part.box(-10.0, 10.0, REAR_SIGHT_Y - 6.0, REAR_SIGHT_Y + 10.0, RAIL_TOP, RAIL_TOP + 4.0, RECEIVER)
part.box(-3.0, 3.0, REAR_SIGHT_Y - 1.0, REAR_SIGHT_Y + 3.5, RAIL_TOP + 3.5, SIGHT_LINE_Z - RING_RADIUS + 0.5, RECEIVER)
inner = circle((0.0, SIGHT_LINE_Z), APERTURE_RADIUS, 24)
outer = circle((0.0, SIGHT_LINE_Z), RING_RADIUS, 24)
for i in range(24):
    j = (i + 1) % 24
    part.prism("y", [inner[i], outer[i], outer[j], inner[j]], REAR_SIGHT_Y, REAR_SIGHT_Y + 2.5, RECEIVER)
for side in (-1.0, 1.0):
    part.prism("y", [(side * 9.5, RAIL_TOP + 3.5), (side * 11.5, RAIL_TOP + 3.5), (side * 11.5, SIGHT_LINE_Z - 6.0),
                     (side * 9.5, SIGHT_LINE_Z - 4.5)], REAR_SIGHT_Y - 4.0, REAR_SIGHT_Y + 8.0, RECEIVER)
part.to_object("IronSightRear", origin=(0.0, REAR_SIGHT_Y - 6.0, RAIL_TOP))
part = Part()
y0, y1 = FRONT_POST_Y
f = FRONT_SIGHT_Y
part.box(-EARS_X[1] - 1.5, EARS_X[1] + 1.5, f, f + 22.0, RAIL_TOP, RAIL_TOP + 4.0, RECEIVER)
part.prism("x", [(y0, RAIL_TOP + 3.5), (y1, RAIL_TOP + 3.5), (y1, SIGHT_LINE_Z - 2.5), (y0 + 2.5, SIGHT_LINE_Z),
                 (y0, SIGHT_LINE_Z)], -POST_HALF_WIDTH, POST_HALF_WIDTH, RECEIVER)
part.cylinder("y", 1.9, (0.0, SIGHT_LINE_Z - 2.4), y0 - 0.15, y0 + 0.2, FRONT_DOT, segments=12)
for side in (-1.0, 1.0):
    part.prism("x", [(f + 2.0, RAIL_TOP + 3.5), (f + 20.0, RAIL_TOP + 3.5), (f + 20.0, SIGHT_LINE_Z - 2.0),
                     (f + 15.0, SIGHT_LINE_Z + 2.5), (f + 7.0, SIGHT_LINE_Z + 2.5), (f + 2.0, SIGHT_LINE_Z - 1.0)],
               *sorted((side * EARS_X[0], side * EARS_X[1])), RECEIVER)
part.to_object("IronSightFront", origin=(0.0, f, RAIL_TOP))
empty("AimPoint", (0.0, REAR_SIGHT_Y, SIGHT_LINE_Z), None)
# The middle of the muzzle, where the shots come out.
empty("MuzzlePoint", (0.0, MUZZLE_Y, BORE_Z), None)
# Shrunk with the gun, so a sight on it keeps its true size next to it.
empty("SightMount", (0.0, SIGHT_MOUNT_Y, RAIL_TOP), None, scale=SCALE)

# The lower: under the receiver from the end plate to the handguard, flat
# underneath where the box hangs, with the box's bracket along each side.
L = LOWER_HALF_WIDTH
part = Part()
part.prism("x", [(0.0, JOINT_Z), (UPPER_FRONT + 6.0, JOINT_Z), (UPPER_FRONT + 6.0, 2.0), (UPPER_FRONT, LOWER_BOTTOM),
                 (20.0, LOWER_BOTTOM), (6.0, -2.0), (0.0, 6.0)], -L, L, POLYMER)
part.to_object("Lower")
part = Part()
for side in (-1.0, 1.0):
    part.box(*sorted((side * (L - 0.5), side * (L + 1.2))), BOX_TOP[0] - BOX_HALF_LENGTH + 3.0,
             BOX_TOP[0] + BOX_HALF_LENGTH - 3.0, LOWER_BOTTOM, LOWER_BOTTOM + 7.0, STEEL)
part.to_object("BoxBracket")

# The grip (lofted round, on its slant, fuller in the palm and flared at the
# bottom) and the trigger guard.
part = Part()
sections = [(6.0, -17.0, 16.0, 12.0, 3.0), (-6.0, -18.0, 17.0, 13.0, 6.0), (-45.0, -18.5, 16.5, 13.5, 7.5),
            (-88.0, -17.5, 16.0, 13.0, 7.5), (-98.0, -19.0, 18.0, 14.0, 6.0)]
part.loft([[on_grip(x, u, v) for x, u in rounded_rect(-half, half, back, front, radius)]
           for v, back, front, half, radius in sections], POLYMER)
b = LOWER_BOTTOM
part.band([(GUARD_FRONT, b + 2.0), (GUARD_FRONT, b - 26.0), (GUARD_FRONT - 8.0, b - 32.0), (GUARD_FRONT - 20.0, b - 34.0),
           (GRIP_TOP[0] + 12.0, b - 34.0), (GRIP_TOP[0] + 6.0, b - 27.0)], 4.5, -6.0, 6.0, POLYMER)
part.to_object("Grip")

part = Part()
# Down from its pin, its tip curling forward towards the muzzle.
t = TRIGGER_Y
part.band([(t, b - 1.0), (t - 0.7, b - 7.0), (t + 0.1, b - 13.0), (t + 2.0, b - 18.0), (t + 4.8, b - 21.0)], 4.5, -3.0,
          3.0, STEEL)
part.to_object("Trigger", origin=(0.0, t, b - 1.0))

# The fire selector on the left over the grip, turning about its hub.
part = Part()
s = GRIP_TOP[0] - 10.0
part.cylinder("x", 5.0, (s, 0.0), -L - 1.5, -L + 0.5, STEEL, segments=14)
part.prism("x", [(s, -1.5), (s, 1.5), (s - 16.0, 4.5), (s - 18.0, 2.0)], -L - 2.5, -L - 1.0, STEEL)
part.to_object("Selector", origin=(-L, s, 0.0))

# The ammo box, built about the middle of its top: ribbed along both sides,
# a seam round its lid, a latch on the front and a chute on the top left
# that the belt comes up out of. The belt (each round in its link) curls out
# to the left and up into the feed port, and drops with the box.
bl, bw, bd = BOX_HALF_LENGTH, BOX_HALF_WIDTH, BOX_DEPTH
part = Part()
part.prism("x", rounded_rect(-bl, bl, -bd, 0.0, 6.0), -bw, bw, BOX)
part.prism("x", rounded_rect(-bl - 0.6, bl + 0.6, -17.0, -13.5, 1.5, per_corner=2), -bw - 0.6, bw + 0.6, BOX)
for side in (-1.0, 1.0):
    for i in range(5):
        z = -30.0 - 15.0 * i
        part.prism("x", rounded_rect(-bl + 10.0, bl - 10.0, z - 3.0, z, 1.2, per_corner=2),
                   *sorted((side * (bw - 0.5), side * (bw + 0.9))), BOX)
part.box(-9.0, 9.0, bl - 0.5, bl + 3.5, -24.0, -7.0, STEEL)
part.box(-6.0, 6.0, bl + 3.0, bl + 5.0, -11.0, -7.0, STEEL)
part.box(-bw + 2.0, -bw + 14.0, -bl + 22.0, bl - 22.0, -1.0, 3.0, STEEL)
port_z = (FEED_PORT_Z[0] + FEED_PORT_Z[1]) / 2.0 - BOX_TOP[1]
belt = [(-bw + 9.0, -3.0), (-bw + 1.0, 4.0), (-bw - 5.0, 13.0), (-bw - 7.0, 24.0), (-bw - 5.5, port_z - 12.0),
        (-bw - 0.5, port_z - 4.0), (-w + 4.0, port_z)]
yc = (FEED_PORT_Y[0] + FEED_PORT_Y[1]) / 2.0 - BOX_TOP[0]
for x, z in spaced(belt, 11.5):
    part.cylinder("y", 5.2, (x, z), yc - 27.0, yc + 14.0, BRASS, segments=14)
    part.prism("y", circle((x, z), 3.6, 12), yc + 14.0, yc + 22.0, COPPER)
    part.prism("y", circle((x, z), 1.8, 10), yc + 22.0, yc + 27.0, COPPER)
    for y_link in (yc - 22.0, yc - 6.0):
        part.cylinder("y", 6.1, (x, z), y_link, y_link + 6.0, STEEL, segments=14)
magazine = part.to_object("Magazine")
place(magazine, Vector((0.0, *BOX_TOP)) * MM, None, (0.0, 0.0, 0.0))


# Everything moves so the middle of the gun's bounds is the origin.
bpy.context.view_layer.update()
meshes = [obj for obj in COLLECTION.objects if obj.type == "MESH"]
corners = [obj.matrix_world @ Vector(c) for obj in meshes for c in obj.bound_box]
low = Vector([min(c[i] for c in corners) for i in range(3)])
high = Vector([max(c[i] for c in corners) for i in range(3)])
middle = (low + high) / 2
for obj in COLLECTION.objects:
    if obj.parent is None:
        obj.location -= middle
size = (high - low) / 0.001
print(f"lmg: {size.x:.1f} wide, {size.z:.1f} high, {size.y:.1f} long (game mm, x{SCALE:.3f} of true size)")
assert abs(size.y - LENGTH) < 0.05, f"the LMG is {size.y:.2f} mm long, not {LENGTH}"

bpy.ops.wm.save_as_mainfile(filepath=f"{ROOT}/art/lmg.blend")
bpy.ops.export_scene.gltf(
    filepath=f"{ROOT}/assets/models/weapons/lmg.glb", export_format="GLB", export_yup=True, export_apply=True
)
