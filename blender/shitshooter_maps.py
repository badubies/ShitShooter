"""ShitShooter map tools for Blender: build a map in Blender, export it as
a .json file into the game's `maps` folder, and play it.

Install: Edit > Preferences > Add-ons > (top right menu) Install from
Disk..., pick this file, tick "ShitShooter map tools". It adds
File > Export > ShitShooter map (.json), and a "ShitShooter" tab in the 3D
view's sidebar (press N) with buttons to export again in one click, check
the map, and add ramps and the markers a course needs.

How a map is read (see blender/README.md for more):

- Every visible mesh is solid, and so is every curve with a bevel or an
  extrusion (no need to convert it). Each loose part is solid as it looks:
  a curve's tube is cut into its sections along the path, one solid each
  (if its profile is convex); a convex part (a box, a wedge) is one solid;
  anything else is built from its faces, each a thin slab under the face.
  Faces steeper than about 45 degrees are surfed; flatter ones are stood
  on.
- A mesh's material gives its colour, and, if its name has a texture's name
  in it (panels, slab, concrete, paint, plaster, brick, cinder, stone,
  rock, wood, boards, metal, corrugated, rust, asphalt, ground), that
  texture. An object whose name starts with "clip" is solid but unseen.
  A material with emission glows in the dark, in its emission colour.
- Light: a Sun light is the game's sun, or its moon (its direction, its
  colour, and its strength: 4 is daylight). Point lights are lamps, and
  ones named "fire..." waver. Spot lights are lamps that shine one way, cast
  shadows and light the mist. The sidebar has the ambient light and the fog.
- Mist and steam, also empties: a Cube empty named "mist" is a box of mist,
  thick at its bottom and nothing at its top (its "density" custom property:
  1 is light); an empty named "steam" is a grate a plume of steam comes up
  out of, as big as its scale.
- Empties mark the rest, by name (".001" endings are fine):
    spawn          where players start, standing, facing its Y axis
                   (one per player you expect, up to 16)
    start          a box (Cube empty): leaving it starts a time trial's clock
    checkpoint 1   boxes to fly through, in order: 1, 2, 3...
    respawn 1      where a fall after checkpoint 1 puts you, facing its Y
                   axis, moving at its "speed" (custom property, m/s)
    finish         a box: through it and the run is over
    finish spawn   where you wait after finishing a race (else a spawn)
    kill           boxes that count as falling off (else: falling 10 m
                   below the lowest solid); unlike the others these can
                   be tilted, to lie along a slope
  A map with a start and a finish is a course (race and time trial); one
  without is played in free for all and team deathmatch.
- The rest of what a built-in map has (see the README):
    a mesh named "terrain"   the ground: sampled on a grid, colours from
                              its vertex colours
    a curve named "road"     a road over it ("width", "paved")
    models from the library  art/map_props.blend (sidebar > Prop)
    flag A, spawn A          a flag and where its holders come in
    spawn blue, spawn red    the two teams' bases
    hill, armor, pad         the hill to hold, armor, jump pads
    zipline 1, zipline 1 to  the two poles of a cable to ride ("height")
    play                     a box round the part that is played in
- A map can be made for one mode instead (sidebar > Made for). Sniper wants:
    spawn          where the runners start, far from the platform
    spawn sniper   where the sniper stands, up on the platform
    finish         a box under the platform: a runner inside it made it
  and no start.
- Blender's metres are the game's metres; Z is up.
"""

bl_info = {
    "name": "ShitShooter map tools",
    "author": "ShitShooter",
    "version": (1, 8, 0),
    "blender": (4, 2, 0),
    "location": "File > Export > ShitShooter map; 3D View > Sidebar > ShitShooter",
    "description": "Build maps for ShitShooter and export them for the game",
    "category": "Import-Export",
}

import base64
import json
import math
import os
import re
import struct

import bmesh
import bpy
from bpy.props import EnumProperty, FloatProperty, StringProperty
from bpy_extras.io_utils import ExportHelper
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

# The format of a file that holds any of what format 2 added (ground, roads,
# models, flags and bases, a hill, pads, armor, a play area). One with none
# of it is written as format 1, which games from before read too. (Ziplines
# came later and changed neither: a game from before them reads the file
# and leaves them out.)
FORMAT = 2
NEW_IN_2 = ("terrain", "roads", "props", "flags", "bases", "hill", "pads", "armor", "play")
# Ziplines, as the game has them (src/zipline.rs): how tall a pole is unless
# it says, the shortest cable, and the steepest (degrees).
ZIP_POLE = 4.0
ZIP_SHORTEST = 6.0
ZIP_STEEPEST = 60.0
TEXTURES = (
    "panels", "slab", "concrete", "paint", "plaster", "brick", "cinder", "stone",
    "rock", "wood", "boards", "metal", "corrugated", "rust", "asphalt", "ground",
)
# The models of the game's library (art/map_props.blend, src/props.rs), by
# name: True for one with collision boxes, which stay square to the map, so
# it turns only by quarter turns; False for one that turns any way (a tree,
# a pole, a rock). A test in the game checks this list against the game's.
PROPS = {
    "house": True, "house_warm": True, "house_tall": True, "house_tall_brick": True,
    "barn": True, "warehouse": True, "chapel": True, "ruin": True, "bunker": True,
    "shed": True, "tent": True, "radio_mast": True, "smokestack": True, "silo": True,
    "bridge": True, "sandbags": True, "barrier": True, "crate": True, "crates": True,
    "barrels": True, "fence": True, "haybale": True, "car": True, "container": True,
    "flagpole": True, "power_pole": False, "lamp_post": False, "well": True,
    "pine": False, "pine_small": False, "oak": False, "birch": False, "bush": False,
    "rock_large": False, "rock_medium": False, "rock_small": False, "rock_flat": False,
    "cliff": False, "watchtower": True, "tank_wreck": True, "bastion": True, "gate": True,
}
# The game's ground is a grid of heights this far apart, unless the scene
# says otherwise (sidebar > Ground grid).
CELL = 2.0
# Ground steeper than this cannot be walked up (its normal's height), and a
# step higher than this is not stepped onto: the game's own numbers.
WALKABLE, STEP_UP = 0.7, 0.5
# A part whose volume is less than this share of its hull's is not convex.
CONVEX = 0.98
# A part that is not convex is built of slabs this thick, under its faces.
SLAB = 0.5


# ---------------------------------------------------------------- reading the scene


def game_point(v):
    """Blender (x, y, z), Z up, to the game's (x, y, z), Y up."""
    return [round(v.x, 4), round(v.z, 4), round(-v.y, 4)]


def game_facing(v):
    """A horizontal direction in Blender to the game's (x, z)."""
    return [round(v.x, 4), round(-v.y, 4)]


def to_srgb(c):
    return [round(x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055, 4) for x in c]


def base_name(obj):
    """Its name in lower case, without a ".001" ending, spaces squeezed."""
    name = re.sub(r"\.\d+$", "", obj.name).lower().replace("_", " ")
    return re.sub(r"\s+", " ", name).strip()


def material_look(mat):
    """A material's colour (sRGB), the texture its name names, if any, and
    how strongly it glows (0: not at all). One that glows does so in its
    emission colour, which is then its colour."""
    if mat is None:
        return [0.6, 0.6, 0.62], None, 0.0
    color = list(mat.diffuse_color)[:3]
    glow = 0.0
    if mat.node_tree:
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                color = list(node.inputs["Base Color"].default_value)[:3]
                strength = node.inputs.get("Emission Strength")
                emission = node.inputs.get("Emission Color") or node.inputs.get("Emission")
                if strength and emission and strength.default_value > 0 and max(emission.default_value[:3]) > 0:
                    color = list(emission.default_value)[:3]
                    glow = round(float(strength.default_value), 3)
                break
    name = mat.name.lower()
    texture = next((t for t in TEXTURES if t in name), None)
    return to_srgb(color), texture, glow


def loose_parts(bm):
    """The vertices of each connected piece of a mesh."""
    seen = set()
    parts = []
    for start in bm.verts:
        if start.index in seen:
            continue
        part, stack = [], [start]
        seen.add(start.index)
        while stack:
            v = stack.pop()
            part.append(v)
            for edge in v.link_edges:
                other = edge.other_vert(v)
                if other.index not in seen:
                    seen.add(other.index)
                    stack.append(other)
        parts.append(part)
    return parts


def part_volume(verts):
    """The volume a closed piece encloses (0 if it is not closed)."""
    faces = {f for v in verts for f in v.link_faces}
    volume = 0.0
    for face in faces:
        loop = [v.co for v in face.verts]
        for i in range(1, len(loop) - 1):
            volume += loop[0].dot(loop[i].cross(loop[i + 1])) / 6.0
    return abs(volume)


def hull(points):
    """The convex hull of `points`: its corners, its faces (indices round
    each, coplanar triangles merged), and its volume; None if the points are
    flat (or a line, or a point), so have no hull."""
    bm = bmesh.new()
    seen = set()
    for p in points:
        # A point twice (a curve's caps meet its sides there) is once.
        key = (round(p.x, 4), round(p.y, 4), round(p.z, 4))
        if key not in seen:
            seen.add(key)
            bm.verts.new(p)
    if len(bm.verts) < 4:
        bm.free()
        return None
    try:
        result = bmesh.ops.convex_hull(bm, input=bm.verts[:], use_existing_faces=False)
    except (RuntimeError, ValueError):
        bm.free()
        return None
    on_hull = {e for e in result["geom"] if isinstance(e, bmesh.types.BMVert)}
    inside = [v for v in bm.verts if v not in on_hull]
    if inside:
        bmesh.ops.delete(bm, geom=inside, context="VERTS")
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(0.5), verts=bm.verts[:], edges=bm.edges[:])
    bm.verts.index_update()
    corners = [v.co.copy() for v in bm.verts]
    faces = [[v.index for v in f.verts] for f in bm.faces]
    volume = abs(bm.calc_volume()) if bm.faces else 0.0
    bm.free()
    if volume < 1e-4 or len(faces) < 4:
        return None
    return corners, faces, volume


def rings_of(part):
    """If a loose part is a tube swept along a path (what a curve with a
    bevel, or one converted to a mesh, is): its rings of corners in order
    along it, each in the same order round. None if it is not one.

    Blender lays such a mesh out ring by ring, each ring its profile's
    corners in turn, so its corners' numbers run on from ring to ring:
    every corner joined to the next round its ring and to the same one in
    the next ring."""
    verts = sorted(part, key=lambda v: v.index)
    first = verts[0].index
    if [v.index - first for v in verts] != list(range(len(verts))):
        return None
    joined = lambda a, b: any(e.other_vert(a) is b for e in a.link_edges)
    # The first corner is joined to the next round, maybe the last round,
    # and the first of the next ring: the highest of those is the ring size.
    k = max((e.other_vert(verts[0]).index - first for e in verts[0].link_edges), default=0)
    if k < 3 or len(verts) % k or len(verts) // k < 2:
        return None
    rings = [verts[r * k:(r + 1) * k] for r in range(len(verts) // k)]
    for r, ring in enumerate(rings):
        for j in range(k - 1):
            if not joined(ring[j], ring[j + 1]):
                return None
        if r + 1 < len(rings) and not all(joined(a, b) for a, b in zip(ring, rings[r + 1])):
            return None
    return [[v.co.copy() for v in ring] for ring in rings]


def band_volume(ring_a, ring_b):
    """The volume between two rings, closed at both: a tube's section as it
    is, to tell if it is convex."""
    bm = bmesh.new()
    a = [bm.verts.new(p) for p in ring_a]
    b = [bm.verts.new(p) for p in ring_b]
    k = len(a)
    try:
        for j in range(k):
            bm.faces.new((a[j], a[(j + 1) % k], b[(j + 1) % k], b[j]))
        bm.faces.new(a)
        bm.faces.new(list(reversed(b)))
    except ValueError:
        bm.free()
        return 0.0
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    volume = abs(bm.calc_volume())
    bm.free()
    return volume


def sections(rings):
    """A tube cut into one solid per section, between each ring and the
    next; None if any section is not convex (a bent profile, a U)."""
    out = []
    for ring_a, ring_b in zip(rings, rings[1:]):
        made = hull(ring_a + ring_b)
        if made is None or band_volume(ring_a, ring_b) < made[2] * CONVEX:
            return None
        out.append(made)
    return out


def is_cap(part, rings):
    """Is a loose part a tube's cap: a flat copy of one of its end rings?"""
    for end in (rings[0], rings[-1]):
        if len(part) == len(end) and all(min((v.co - p).length for p in end) < 1e-4 for v in part):
            return True
    return False


def solid_of(corners, faces, look, visible):
    color, texture, glow = look
    solid = {"corners": [game_point(c) for c in corners], "faces": faces, "color": color}
    if texture:
        solid["texture"] = texture
    if glow:
        solid["glow"] = glow
    if not visible:
        solid["visible"] = False
    return solid


# Objects that are, or are made into, meshes: a curve with a bevel or an
# extrusion makes one, and so does text.
SHAPES = {"MESH", "CURVE", "SURFACE", "FONT", "META"}


def solids(context, problems):
    """Every visible shape's loose parts, as the game's solids. A tube swept
    along a path (a curve with a bevel) is cut into its sections, each one
    solid. A convex part is one solid, the part itself. Any other (bent,
    open, or flat) is a shell: each of its faces is a thin slab under the
    face, so it collides just as it looks."""
    out = []
    depsgraph = context.evaluated_depsgraph_get()
    for obj in context.scene.objects:
        if obj.type not in SHAPES or not obj.visible_get():
            continue
        # The ground, the roads and the library's models are not solids.
        if is_terrain(obj) or is_road(obj) or prop_name(obj):
            continue
        evaluated = obj.evaluated_get(depsgraph)
        try:
            mesh = evaluated.to_mesh()
        except RuntimeError:
            continue
        if mesh is None or not mesh.vertices:
            evaluated.to_mesh_clear()
            continue
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.transform(obj.matrix_world)
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        materials = [slot.material for slot in obj.material_slots]
        looks = [material_look(m) for m in materials] or [material_look(None)]
        visible = not base_name(obj).startswith("clip")
        # Tubes swept along a path (curves with a bevel): one solid for each
        # section between one ring and the next, and their caps left out.
        parts = loose_parts(bm)
        done, cut = set(), 0
        for part in parts:
            rings = rings_of(part)
            pieces = sections(rings) if rings else None
            if not pieces:
                continue
            faces = [f for v in part for f in v.link_faces]
            index = max((f.material_index for f in faces), key=[f.material_index for f in faces].count, default=0)
            for corners, shape, _ in pieces:
                out.append(solid_of(corners, shape, looks[min(index, len(looks) - 1)], visible))
            done.update(part)
            done.update(v for other in parts if is_cap(other, rings) for v in other)
            cut += 1
        if cut:
            problems.append(f"{obj.name}: cut into sections along its path ({cut} tube(s))")
        if done:
            bmesh.ops.delete(bm, geom=list(done), context="VERTS")
        if not bm.verts:
            bm.free()
            evaluated.to_mesh_clear()
            continue
        # Two corners in one place (where a curve's caps meet its sides) are one.
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-4)
        bm.verts.ensure_lookup_table()
        bm.verts.index_update()
        shells = 0
        for n, part in enumerate(loose_parts(bm)):
            label = obj.name if n == 0 else f"{obj.name} (part {n + 1})"
            faces = list({f for v in part for f in v.link_faces})
            # Outward faces, where the part is closed: to tell if it is convex
            # by its volume, and so a shell's slabs go inward.
            if faces:
                bmesh.ops.recalc_face_normals(bm, faces=faces)
            made = hull([v.co for v in part])
            if made and part_volume(part) >= made[2] * CONVEX:
                index = max((f.material_index for f in faces), key=[f.material_index for f in faces].count, default=0)
                out.append(solid_of(made[0], made[1], looks[min(index, len(looks) - 1)], visible))
                continue
            if not faces:
                problems.append(f"{label}: no faces, left out")
                continue
            # Each slab's inner corners go in along its corners' averaged
            # normals, which neighbouring slabs share: so they meet flush,
            # and none pokes out past the face beside it at a sharp edge.
            bm.normal_update()
            inner = {v: v.co - v.normal * SLAB for v in part}
            for face in faces:
                if face.calc_area() < 1e-6:
                    continue
                top = [v.co.copy() for v in face.verts]
                slab = hull(top + [inner[v] for v in face.verts])
                if slab:
                    out.append(solid_of(slab[0], slab[1], looks[min(face.material_index, len(looks) - 1)], visible))
            shells += 1
        if shells:
            problems.append(f"{obj.name}: {shells} part(s) not convex, so built from their faces (fine for curved ramps; a convex piece is lighter)")
        bm.free()
        evaluated.to_mesh_clear()
    return out


# The game's daylight (lux) is a Sun light of this strength.
DAYLIGHT, DAY_STRENGTH = 10000.0, 4.0
# A point light's watts times this is its brightness in the game (lumens).
LUMENS_PER_WATT = 1000.0
# What the game does when a map says nothing.
AMBIENT = 480.0


def lighting(context, problems):
    """How the scene is lit, where that is not plain daylight (None if it
    is), and its lamps: the Sun light is the sun or the moon, the point
    lights are lamps, and those named "fire..." waver."""
    scene = context.scene
    light, lamps, suns = {}, [], []
    for obj in scene.objects:
        if obj.type != "LIGHT" or not obj.visible_get():
            continue
        if obj.data.type == "SUN":
            suns.append(obj)
        elif obj.data.type in ("POINT", "SPOT"):
            lamp = {
                "at": game_point(obj.matrix_world.translation),
                "color": to_srgb(list(obj.data.color)),
                "power": round(obj.data.energy * LUMENS_PER_WATT, 1),
                "range": round(obj.data.cutoff_distance, 2) if getattr(obj.data, "use_custom_distance", False) else 25.0,
            }
            if obj.data.type == "SPOT":
                # A spot shines along its -Z.
                towards = (obj.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
                lamp["spot"] = {"to": game_point(towards), "angle": round(math.degrees(obj.data.spot_size), 1), "blend": round(obj.data.spot_blend, 3)}
                if obj.data.spot_size > math.radians(160):
                    problems.append(f"{obj.name}: the game's spot lamps are 160 degrees across at most")
            elif base_name(obj).startswith("fire"):
                lamp["flicker"] = True
            lamps.append((obj.name, lamp))
        else:
            problems.append(f"{obj.name}: only Sun, Point and Spot lights light the game")
    if suns:
        sun = sorted(suns, key=lambda o: o.name)[0]
        if len(suns) > 1:
            problems.append(f"{len(suns)} Sun lights: {sun.name} is the game's")
        # A sun shines along its -Z: it is seen along its +Z.
        towards = (sun.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
        if towards.z <= 0.02:
            problems.append(f"{sun.name}: shines from below the horizon; the game's sun is left where it is by day")
        else:
            light["sun_from"] = game_point(towards * 300.0)
        light["sun"] = round(sun.data.energy / DAY_STRENGTH * DAYLIGHT, 1)
        light["sun_color"] = to_srgb(list(sun.data.color))
    ambient = getattr(scene, "shitshooter_ambient", AMBIENT)
    if abs(ambient - AMBIENT) > 1e-3:
        light["ambient"] = round(ambient, 1)
    start, end = getattr(scene, "shitshooter_fog_start", 0.0), getattr(scene, "shitshooter_fog_end", 0.0)
    if end > 0:
        if end > start:
            light["fog"] = [round(start, 1), round(end, 1)]
        else:
            problems.append("the fog ends before it starts: left as the game makes it")
    lamps.sort(key=lambda item: item[0])
    if len(lamps) > 64:
        problems.append(f"{len(lamps)} lamps: the game lights the first 64 by name")
    return light or None, [lamp for _, lamp in lamps]


def facing(obj, problems):
    """Which way an empty faces: its Y axis, flattened."""
    m = obj.matrix_world.to_3x3()
    forward, up = m @ Vector((0, 1, 0)), m @ Vector((0, 0, 1))
    if up.normalized().z < 0.99:
        problems.append(f"{obj.name}: tilted; only its turn about Z counts")
    flat = Vector((forward.x, forward.y, 0))
    if flat.length < 1e-6:
        problems.append(f"{obj.name}: its Y axis points straight up or down; facing -Y")
        flat = Vector((0, -1, 0))
    return game_facing(flat.normalized())


def marker(obj, problems):
    out = {"at": game_point(obj.matrix_world.translation), "facing": facing(obj, problems)}
    speed = obj.get("speed")
    if speed:
        out["speed"] = float(speed)
    return out


# What a map is made for (the scene's "Made for"): the game's key for the
# mode, and what it is called here.
MADE_FOR = {
    "SNIPER": ("sniper", "a sniper map"),
    "CONQUEST": ("conquest", "a conquest map"),
    "HILL": ("hill", "a king of the hill map"),
}


def made_for(context):
    """The mode the scene is made for ("SNIPER"), or "AUTO"."""
    return getattr(context.scene, "shitshooter_mode", "AUTO")


def kind_of(data):
    """What a map file is, in a word or two, for the messages."""
    for key, name in MADE_FOR.values():
        if key in data.get("modes", []):
            return name
    if "start" in data:
        return "a course"
    return "a conquest map (and free for all)" if "flags" in data and "bases" in data else "a free-for-all map"


def gate(obj, problems):
    if obj.empty_display_type != "CUBE":
        problems.append(f"{obj.name}: shown as a box (Cube empty) it would show its size; its display size and scale are used")
    size = obj.empty_display_size
    scale = obj.matrix_world.to_scale()
    return {
        "center": game_point(obj.matrix_world.translation),
        # Across (X), up (Z), along (Y), in the game's order.
        "half": [round(abs(size * scale.x), 4), round(abs(size * scale.z), 4), round(abs(size * scale.y), 4)],
        "facing": facing(obj, problems),
    }


def kill_box(obj, problems):
    """A kill zone: a gate's box, plus its axes, so it can be turned any way
    (a slab tipped to lie under a slope)."""
    out = gate(obj, [])
    if obj.empty_display_type != "CUBE":
        problems.append(f"{obj.name}: shown as a box (Cube empty) it would show its size; its display size and scale are used")
    m = obj.matrix_world.to_3x3()
    # Across (X), up (Z), along (Y), in the game's order and coordinates.
    out["axes"] = [game_point((m @ Vector(axis)).normalized()) for axis in ((1, 0, 0), (0, 0, 1), (0, 1, 0))]
    return out


def inside(point, box):
    """Is a marker's point inside a gate (roughly: within its turned box)?"""
    c, h, f = box["center"], box["half"], box["facing"]
    d = [point[0] - c[0], point[1] - c[1], point[2] - c[2]]
    along = d[0] * f[0] + d[2] * f[1]
    across = d[0] * f[1] - d[2] * f[0]
    return abs(across) <= h[0] and abs(d[1]) <= h[1] + 2 and abs(along) <= h[2]


# ---------------------------------------------------------------- the library's models


def library_path(scene=None):
    """Where the game's models are, art/map_props.blend: where the scene
    says, or in the repository this file is in. None if it is not found."""
    said = getattr(scene, "shitshooter_library", "") if scene else ""
    here = os.path.dirname(os.path.abspath(__file__))
    for guess in (bpy.path.abspath(said) if said else None, os.path.join(here, "..", "art", "map_props.blend"), os.path.join(here, "map_props.blend")):
        if guess and os.path.exists(guess):
            return os.path.normpath(guess)
    return None


def prop_name(obj):
    """Which of the library's models an object is, if it is one: a mesh
    object whose mesh is linked from the library."""
    if obj.type == "MESH" and obj.data.library is not None and obj.data.name in PROPS:
        return obj.data.name
    return None


def prop_mesh(name, scene=None):
    """The library's mesh of a model, linked, so it follows the library."""
    if name not in PROPS:
        raise ValueError(f"{name} is not one of the game's models: {', '.join(PROPS)}")
    for mesh in bpy.data.meshes:
        if mesh.library is not None and mesh.name == name:
            return mesh
    path = library_path(scene)
    if path is None:
        raise ValueError("the game's models (art/map_props.blend) were not found: say where they are in the sidebar (Models)")
    with bpy.data.libraries.load(path, link=True, relative=bool(bpy.data.filepath)) as (found, wanted):
        if name not in found.meshes:
            raise ValueError(f"{os.path.basename(path)} has no {name}")
        wanted.meshes = [name]
    return wanted.meshes[0]


def prop(name, x, y, z=None, turn=0.0, scale=1.0, collection=None, scene=None):
    """Stands one of the library's models at (x, y), turned `turn` degrees
    about Z, on the ground (the mesh named "terrain") unless `z` says how
    high. For a script: `prop("car", 12, -40, turn=90)`."""
    scene = scene or bpy.context.scene
    if z is None:
        z = ground_at(x, y, scene) or 0.0
    obj = bpy.data.objects.new(name, prop_mesh(name, scene))
    obj.location = (x, y, z)
    obj.rotation_euler = (0, 0, math.radians(turn))
    obj.scale = (scale, scale, scale)
    (collection or scene.collection).objects.link(obj)
    return obj


def prop_of(obj, fatal):
    """A library model as the file has it; what is wrong with how it stands
    stops the export."""
    name = prop_name(obj)
    at, turned, scale = obj.matrix_world.decompose()
    up, along = turned @ Vector((0, 0, 1)), turned @ Vector((1, 0, 0))
    out = {"prop": name, "at": game_point(at)}
    if up.z < 0.9995:
        fatal.append(f"{obj.name}: tilted; a model from the library only turns about Z (make it a mesh of your own to lay it down)")
        return out
    if min(scale) <= 0 or max(scale) - min(scale) > 0.01 * max(scale):
        fatal.append(f"{obj.name}: stretched; a model from the library is scaled the same every way")
        return out
    turn = math.degrees(math.atan2(along.y, along.x))
    quarters = turn / 90.0
    square = abs(quarters - round(quarters)) < 0.01
    if PROPS[name] and not square:
        fatal.append(f"{obj.name}: turned {turn:.0f} degrees; a {name} blocks as a box square to the map, so it only turns by quarter turns (0, 90, 180, 270)")
        return out
    turn = round(quarters) * 90.0 % 360.0 if square else round(turn % 360.0, 2)
    if turn:
        out["turn"] = turn
    if abs(scale.x - 1.0) > 1e-3:
        out["scale"] = round(scale.x, 3)
    return out


# ---------------------------------------------------------------- the ground and its roads


def is_terrain(obj):
    return obj.type == "MESH" and base_name(obj).startswith("terrain")


def is_road(obj):
    return obj.type == "CURVE" and base_name(obj).startswith("road")


def terrain_object(scene):
    """The mesh that is the ground, if the scene has one."""
    found = sorted((o for o in scene.objects if is_terrain(o) and o.visible_get()), key=lambda o: o.name)
    return found[0] if found else None


def _hash(x, z, seed):
    h = ((x & 0xFFFFFFFF) * 0x8DA6B343 ^ (z & 0xFFFFFFFF) * 0xD8163841 ^ (seed & 0xFFFFFFFF) * 0xCB1AB31F) & 0xFFFFFFFF
    h ^= h >> 13
    h = h * 0x5BD1E995 & 0xFFFFFFFF
    h ^= h >> 15
    return (h & 0xFFFF) / 32767.5 - 1.0


def noise(x, z, seed):
    """Smooth value noise in about -1..1, `seed` picking one of many fields:
    the game's own (`terrain.rs`), so ground made with it here is the ground
    a built-in map would have."""
    x0, z0 = math.floor(x), math.floor(z)
    fx, fz = x - x0, z - z0
    sx, sz = fx * fx * (3.0 - 2.0 * fx), fz * fz * (3.0 - 2.0 * fz)
    top = _hash(x0, z0, seed) + (_hash(x0 + 1, z0, seed) - _hash(x0, z0, seed)) * sx
    bottom = _hash(x0, z0 + 1, seed) + (_hash(x0 + 1, z0 + 1, seed) - _hash(x0, z0 + 1, seed)) * sx
    return top + (bottom - top) * sz


def fractal(x, z, octaves, seed):
    """Several octaves of `noise`, each half as strong and twice as fine."""
    total, amp, freq, norm = 0.0, 1.0, 1.0, 0.0
    for octave in range(octaves):
        total += noise(x * freq, z * freq, seed + octave * 7919) * amp
        norm += amp
        amp *= 0.5
        freq *= 2.0
    return total / norm


def smoothstep(edge0, edge1, x):
    t = min(max((x - edge0) / (edge1 - edge0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def terrain_mesh(side, height, color=None, cell=CELL, center=(0.0, 0.0), collection=None, scene=None):
    """Makes the ground for a script: a mesh named "terrain", `side` metres
    square about `center`, a corner every `cell` metres, each at
    `height(x, y)`, and coloured `color(x, y, z)` (sRGB) if that is given.
    The user can sculpt and paint it afterwards: it is exported as it is."""
    scene = scene or bpy.context.scene
    n = int(round(side / cell)) + 1
    x0, y0 = center[0] - (n - 1) * cell / 2.0, center[1] - (n - 1) * cell / 2.0
    verts = [(x0 + i * cell, y0 + j * cell, 0.0) for j in range(n) for i in range(n)]
    verts = [(x, y, float(height(x, y))) for x, y, _ in verts]
    faces = [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(n - 1) for i in range(n - 1)]
    mesh = bpy.data.meshes.new("terrain")
    mesh.from_pydata(verts, [], faces)
    mat = bpy.data.materials.new("Terrain ground")
    mesh.materials.append(mat)
    if color is not None:
        paint = mesh.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        for index, (x, y, z) in enumerate(verts):
            paint.data[index].color_srgb = (*color(x, y, z), 1.0)
        # Shown in the viewport as it will be in the game.
        mat.use_nodes = True
        nodes, links = mat.node_tree.nodes, mat.node_tree.links
        shader = nodes.get("Principled BSDF")
        if shader:
            source = nodes.new("ShaderNodeVertexColor")
            source.layer_name = "Col"
            links.new(source.outputs["Color"], shader.inputs["Base Color"])
            shader.inputs["Roughness"].default_value = 0.95
    mesh.update()
    obj = bpy.data.objects.new("terrain", mesh)
    (collection or scene.collection).objects.link(obj)
    _TREES.clear()
    return obj


# The ground's mesh as something to cast rays at, kept while a script
# stands many things on it.
_TREES = {}


def ground_tree(obj, depsgraph=None, keep=False):
    """The ground as it is in the world (modifiers applied), to cast rays
    at: (tree, the mesh's corners, its faces, their colours or None)."""
    if keep and obj.name in _TREES:
        return _TREES[obj.name]
    depsgraph = depsgraph or bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    world = obj.matrix_world
    corners = [world @ v.co for v in mesh.vertices]
    faces = [tuple(poly.vertices) for poly in mesh.polygons]
    paint = mesh.color_attributes.active_color or (mesh.color_attributes[0] if len(mesh.color_attributes) else None)
    colors = None
    if paint is not None and paint.domain in ("POINT", "CORNER") and paint.data_type in ("FLOAT_COLOR", "BYTE_COLOR"):
        colors = [None] * len(corners)
        if paint.domain == "POINT":
            colors = [tuple(item.color_srgb)[:3] for item in paint.data]
        else:
            for loop in mesh.loops:
                colors[loop.vertex_index] = tuple(paint.data[loop.index].color_srgb)[:3]
            colors = [c or (0.33, 0.45, 0.19) for c in colors]
    evaluated.to_mesh_clear()
    made = (BVHTree.FromPolygons(corners, faces), corners, faces, colors) if faces else None
    if keep:
        _TREES[obj.name] = made
    return made


def ground_at(x, y, scene=None):
    """How high the ground (the mesh named "terrain") is at (x, y); None
    off it, or with no ground."""
    obj = terrain_object(scene or bpy.context.scene)
    made = ground_tree(obj, keep=True) if obj else None
    if not made:
        return None
    hit = made[0].ray_cast(Vector((x, y, 10000.0)), Vector((0, 0, -1)))
    return hit[0].z if hit[0] is not None else None


def sample_ground(obj, cell, depsgraph, problems):
    """The ground as the game has it: a square grid of heights `cell` apart,
    each where a ray straight down meets the mesh, with the mesh's colour
    there if it is painted. So whatever the mesh is, the game gets a clean
    grid. None if the mesh has no faces."""
    made = ground_tree(obj, depsgraph)
    if not made:
        problems.append(f"{obj.name}: no faces, so no ground")
        return None
    tree, corners, faces, colors = made
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners)))
    top = max(c.z for c in corners) + 10.0
    # A square, the mesh's longer side wide, about its middle.
    n = int(math.floor(max(hi.x - lo.x, hi.y - lo.y) / cell + 1e-4)) + 1
    if n < 2:
        problems.append(f"{obj.name}: smaller than one square of the grid ({cell:g} m), so no ground")
        return None
    if n > 1025:
        problems.append(f"{obj.name}: {n} corners a side at {cell:g} m apart; the game takes 1025 at most, so a wider grid is used")
        cell = max(hi.x - lo.x, hi.y - lo.y) / 1024.0
        n = 1025
    side = (n - 1) * cell
    x0, y1 = (lo.x + hi.x - side) / 2.0, (lo.y + hi.y + side) / 2.0
    down = Vector((0, 0, -1))
    # Just inside the mesh's edge, where a ray down its very edge may miss.
    inside = lambda v, a, b: min(max(v, a + 1e-3), b - 1e-3)
    heights, paints, missed = [], [], []
    for j in range(n):
        for i in range(n):
            x, y = x0 + i * cell, y1 - j * cell
            at, _, face, _ = tree.ray_cast(Vector((inside(x, lo.x, hi.x), inside(y, lo.y, hi.y), top)), down)
            if at is None:
                missed.append(len(heights))
                heights.append(None)
                paints.append(None)
                continue
            heights.append(at.z)
            if colors:
                nearest = min(faces[face], key=lambda v: (corners[v] - at).length_squared)
                paints.append(colors[nearest])
    if len(missed) == len(heights):
        problems.append(f"{obj.name}: nothing under the grid, so no ground")
        return None
    if missed:
        # Off the mesh (it is not square): as the nearest corner that is on it.
        problems.append(f"{obj.name}: {len(missed)} corner(s) of the game's square grid are off the mesh; they take the height of the nearest that is on it")
        todo = set(missed)
        while todo:
            filled = {}
            for index in todo:
                i, j = index % n, index // n
                near = [heights[b * n + a] for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= a < n and 0 <= b < n and (b * n + a) not in todo]
                near_at = [b * n + a for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= a < n and 0 <= b < n and (b * n + a) not in todo]
                if near:
                    filled[index] = (sum(near) / len(near), paints[near_at[0]] if colors else None)
            for index, (height, paint) in filled.items():
                heights[index] = height
                if colors:
                    paints[index] = paint
            todo -= set(filled)
    if max(abs(h) for h in heights) > 327.0:
        problems.append(f"{obj.name}: higher or lower than 327 m, which is as far as the game's ground goes")
    # Banks: the game's ground between corners is a straight slope, so a bank
    # whose top and bottom are not on the grid's lines comes out a slope.
    walked, off, where = 0, 0, []
    for j in range(n - 1):
        for i in range(n - 1):
            h = [heights[j * n + i], heights[j * n + i + 1], heights[(j + 1) * n + i], heights[(j + 1) * n + i + 1]]
            if max(h) - min(h) <= STEP_UP:
                continue
            x, y = x0 + (i + 0.5) * cell, y1 - (j + 0.5) * cell
            at, normal, _, _ = tree.ray_cast(Vector((x, y, top)), down)
            if at is None:
                continue
            # The game's two triangles of this square, and how steep each is.
            slopes = (Vector((h[0] - h[1], h[1] - h[3], cell)).normalized().z, Vector((h[2] - h[3], h[0] - h[2], cell)).normalized().z)
            if abs(normal.z) < WALKABLE and max(slopes) >= WALKABLE:
                walked += 1
                where.append((round(x), round(y)))
            elif abs(at.z - (h[0] + h[3]) / 2.0) > 0.75:
                off += 1
    if walked:
        spots = ", ".join(f"({x}, {y})" for x, y in where[:6])
        problems.append(f"{obj.name}: {walked} place(s) where a bank too steep to walk in Blender comes out a slope the game lets you walk up, near {spots}: put its top and bottom on the grid's lines ({cell:g} m apart), or make it a solid")
    if off:
        problems.append(f"{obj.name}: {off} place(s) where the game's ground is more than 0.75 m off the mesh between the grid's corners (an edge that is not on the grid's lines)")
    packed = struct.pack(f"<{len(heights)}h", *(int(round(min(max(h, -327.0), 327.0) * 100)) for h in heights))
    out = {
        # The game's x and z of the first corner: Blender's -Y is its +Z.
        "origin": [round(x0, 4), round(-y1, 4)],
        "cell": round(cell, 4),
        "size": n,
        "heights": base64.b64encode(packed).decode("ascii"),
    }
    if colors:
        flat = bytes(int(round(min(max(c, 0.0), 1.0) * 255)) for paint in paints for c in paint)
        out["colors"] = base64.b64encode(flat).decode("ascii")
    return out


def road_of(obj, depsgraph, problems):
    """A curve named "road" as the game's roads: one for each of its
    splines, along its points."""
    evaluated = obj.evaluated_get(depsgraph)
    try:
        mesh = evaluated.to_mesh()
    except RuntimeError:
        return []
    world = obj.matrix_world
    points = [world @ v.co for v in mesh.vertices] if mesh else []
    joined = {tuple(sorted(edge.vertices)) for edge in mesh.edges} if mesh else set()
    evaluated.to_mesh_clear()
    if obj.data.bevel_depth > 0 or obj.data.extrude > 0 or obj.data.bevel_object is not None:
        problems.append(f"{obj.name}: a road is drawn by the game along the curve; its bevel is left out")
        return []
    width = float(obj.get("width", 6.0))
    paved = bool(obj.get("paved", True))
    lines, line = [], []
    for index, point in enumerate(points):
        if line and (index - 1, index) not in joined:
            lines.append(line)
            line = []
        # A point every half metre at most.
        if not line or (Vector((point.x, point.y)) - Vector(line[-1])).length > 0.5 or index == len(points) - 1:
            line.append((point.x, point.y))
    lines.append(line)
    roads = [{"points": [[round(x, 3), round(-y, 3)] for x, y in line], "width": round(width, 3)} for line in lines if len(line) >= 2]
    if not paved:
        for road in roads:
            road["paved"] = False
    if not roads:
        problems.append(f"{obj.name}: a road needs at least two points")
    return roads


def read_map(context):
    """The scene as a map file, and what is wrong with it: (map, problems,
    fatal) where fatal problems stop the export."""
    # Every object's place, up to date (a script may just have moved them).
    context.view_layer.update()
    problems, fatal = [], []
    found = {"spawns": [], "posts": [], "checkpoints": {}, "respawns": {}, "kills": [], "mist": [], "steam": [],
             "flags": {}, "flag spawns": {}, "bases": ([], []), "pads": {}, "pad targets": {}, "armor": [],
             "zips": {}, "zip targets": {}}
    start = finish = finish_spawn = hill = play = None
    mode = made_for(context)
    for obj in context.scene.objects:
        if obj.type != "EMPTY" or not obj.visible_get():
            continue
        name = base_name(obj)
        number = re.match(r"(checkpoint|respawn) ?(\d+)$", name)
        flag = re.match(r"(flag|spawn) ([a-h])$", name)
        pad = re.match(r"pad ?(\d*)( to)?$", name)
        zip_ = re.match(r"zip(?:line)? ?(\d*)( to)?$", name)
        if name == "finish spawn":
            finish_spawn = marker(obj, problems)
        elif flag and flag.group(1) == "flag":
            if flag.group(2) in found["flags"]:
                fatal.append(f"two flags called {flag.group(2).upper()}")
            at = {"name": flag.group(2).upper(), "at": game_point(obj.matrix_world.translation)}
            # A Circle or Sphere empty shows how far the flag reaches.
            if obj.empty_display_type in ("CIRCLE", "SPHERE"):
                reach = obj.empty_display_size * max(abs(x) for x in obj.matrix_world.to_scale())
                if abs(reach - 11.0) > 1e-3:
                    at["radius"] = round(reach, 2)
            found["flags"][flag.group(2)] = at
        elif flag:
            found["flag spawns"].setdefault(flag.group(2), []).append((obj.name, marker(obj, problems)))
        elif name in ("spawn blue", "spawn red"):
            found["bases"][name == "spawn red"].append((obj.name, marker(obj, problems)))
        elif name == "hill":
            hill = game_point(obj.matrix_world.translation)
        elif name.startswith("armor"):
            found["armor"].append((obj.name, game_point(obj.matrix_world.translation)))
        elif pad and pad.group(2):
            found["pad targets"][pad.group(1)] = game_point(obj.matrix_world.translation)
        elif pad:
            if pad.group(1) in found["pads"] and pad.group(1):
                fatal.append(f"two pads numbered {pad.group(1)}: number each pad that throws you somewhere, and its \"pad {pad.group(1)} to\"")
            found["pads"].setdefault(pad.group(1), []).append(obj)
        elif zip_:
            ends = found["zip targets" if zip_.group(2) else "zips"]
            if zip_.group(1) in ends:
                fatal.append(f"two ziplines numbered {zip_.group(1) or 'nothing'}: number each cable's two poles alike, \"zipline 1\" and \"zipline 1 to\"")
            ends[zip_.group(1)] = obj
        elif name == "play":
            box = gate(obj, problems)
            if abs(box["facing"][0]) > 0.02 and abs(box["facing"][1]) > 0.02:
                problems.append(f"{obj.name}: turned; the part that is played in is square to the map, so the box round it is used")
            across, along = (box["half"][0], box["half"][2]) if abs(box["facing"][1]) >= abs(box["facing"][0]) else (box["half"][2], box["half"][0])
            if abs(box["facing"][0]) > 0.02 and abs(box["facing"][1]) > 0.02:
                across = along = math.hypot(across, along)
            c = box["center"]
            play = [[round(c[0] - across, 3), round(c[2] - along, 3)], [round(c[0] + across, 3), round(c[2] + along, 3)]]
        elif name.startswith("spawn") and "sniper" in name:
            found["posts"].append((obj.name, dict(marker(obj, problems), role="sniper")))
        elif name.startswith("spawn"):
            found["spawns"].append((obj.name, marker(obj, problems)))
        elif name == "start":
            start = gate(obj, problems)
        elif name == "finish":
            finish = gate(obj, problems)
        elif name.startswith("kill"):
            found["kills"].append(kill_box(obj, problems))
        elif name.startswith("mist"):
            box = gate(obj, problems)
            density = float(obj.get("density", 1.0))
            if density != 1.0:
                box["density"] = round(density, 3)
            found["mist"].append((obj.name, box))
        elif name.startswith("steam"):
            vent = {"at": game_point(obj.matrix_world.translation)}
            size = max(abs(s) for s in obj.matrix_world.to_scale())
            if abs(size - 1.0) > 1e-3:
                vent["size"] = round(size, 3)
            found["steam"].append((obj.name, vent))
        elif number and number.group(1) == "checkpoint":
            found["checkpoints"][int(number.group(2))] = gate(obj, problems)
        elif number:
            found["respawns"][int(number.group(2))] = marker(obj, problems)
    found["spawns"].sort(key=lambda item: item[0])
    found["posts"].sort(key=lambda item: item[0])
    spawns = [m for _, m in found["spawns"]]
    posts = [m for _, m in found["posts"]]

    shapes = solids(context, problems)
    depsgraph = context.evaluated_depsgraph_get()

    # The ground, the roads over it, and the library's models standing on it.
    cell = getattr(context.scene, "shitshooter_cell", CELL)
    ground_obj = terrain_object(context.scene)
    ground = sample_ground(ground_obj, cell, depsgraph, problems) if ground_obj else None
    extra = [o.name for o in context.scene.objects if is_terrain(o) and o.visible_get() and o is not ground_obj]
    if extra:
        problems.append(f"more than one terrain: {ground_obj.name} is the ground, and {', '.join(extra)} are left out (join them, or name them something else to make them solids)")
    roads = []
    for obj in sorted((o for o in context.scene.objects if is_road(o) and o.visible_get()), key=lambda o: o.name):
        roads += road_of(obj, depsgraph, problems)
    if roads and not ground:
        problems.append("roads are drawn over the ground: with no mesh named terrain they are left out")
        roads = []
    props = [prop_of(o, fatal) for o in sorted((o for o in context.scene.objects if prop_name(o) and o.visible_get()), key=lambda o: o.name)]
    strangers = [o.name for o in context.scene.objects if o.type == "MESH" and o.data.library is not None and not prop_name(o) and o.visible_get()]
    if strangers:
        problems.append(f"linked from another file, but not the game's models, so made into solids: {', '.join(strangers[:8])}")
    if any(p["prop"] == "flagpole" for p in props):
        problems.append("a flagpole from the library: the game stands one at every flag by itself")

    # Conquest: the flags with the spawns round each, and the two bases.
    flags = []
    for letter in sorted(found["flags"]):
        flag = found["flags"][letter]
        flag["spawns"] = [m for _, m in sorted(found["flag spawns"].get(letter, []), key=lambda item: item[0])]
        if not flag["spawns"]:
            problems.append(f"flag {flag['name']} has no spawns: add some round it, named \"spawn {flag['name']}\"")
        flags.append(flag)
    for letter in sorted(set(found["flag spawns"]) - set(found["flags"])):
        problems.append(f"spawns for a flag {letter.upper()} that is not there: left out")
    bases = [[m for _, m in sorted(base, key=lambda item: item[0])] for base in found["bases"]]
    conquest = len(flags) >= 2 and all(flag["spawns"] for flag in flags) and all(bases)
    if (flags or any(bases)) and not conquest:
        missing = "at least two flags" if len(flags) < 2 else "spawns round every flag" if not all(flag["spawns"] for flag in flags) else "a base for each team (empties named \"spawn blue\" and \"spawn red\")"
        (fatal if mode == "CONQUEST" else problems).append(f"not a conquest map yet: it needs {missing}")
    elif mode == "CONQUEST" and not conquest:
        fatal.append("a conquest map needs at least two flags (flag A, flag B...), spawns round each (spawn A...), and a base for each team (spawn blue, spawn red)")
    if len(flags) > 8:
        fatal.append(f"{len(flags)} flags: the game has 8 at most (A to H)")
    if mode == "HILL" and hill is None:
        fatal.append("no hill: add one where the zone to hold is (sidebar > ShitShooter > Hill)")

    # Jump pads: one with a "pad N to" throws you there, any other straight up.
    pads = []
    for number in sorted(found["pads"]):
        for obj in sorted(found["pads"][number], key=lambda o: o.name):
            pad = {"at": game_point(obj.matrix_world.translation)}
            half = obj.empty_display_size * max(abs(x) for x in obj.matrix_world.to_scale()[:2]) if obj.empty_display_type == "CUBE" else 1.0
            if abs(half - 1.0) > 1e-3:
                pad["half"] = round(half, 3)
            if number and number in found["pad targets"]:
                pad["to"] = found["pad targets"][number]
                if "over" in obj:
                    pad["over"] = round(float(obj["over"]), 2)
            elif "up" in obj:
                pad["up"] = round(float(obj["up"]), 2)
            pads.append(pad)
    for number in sorted(set(found["pad targets"]) - set(found["pads"])):
        problems.append(f"\"pad {number} to\" with no \"pad {number}\" to throw anybody there: left out")
    # Ziplines: a cable from the top of the pole at "zipline N" to the top
    # of the one at "zipline N to".
    ziplines = []
    for number in sorted(found["zips"]):
        a, b = found["zips"][number], found["zip targets"].get(number)
        if b is None:
            problems.append(f"{a.name} with no \"{base_name(a)} to\" for the other end of its cable: left out")
            continue
        heights = [max(0.0, float(o.get("height", ZIP_POLE))) for o in (a, b)]
        tops = [o.matrix_world.translation + Vector((0, 0, h)) for o, h in zip((a, b), heights)]
        cable = tops[1] - tops[0]
        if cable.length < ZIP_SHORTEST:
            fatal.append(f"{a.name}: its cable is {cable.length:.1f} m long; a zipline is {ZIP_SHORTEST:g} m at least")
            continue
        steep = math.degrees(math.asin(min(1.0, abs(cable.z) / cable.length)))
        if steep > ZIP_STEEPEST:
            fatal.append(f"{a.name}: its cable climbs {steep:.0f} degrees; a zipline is no steeper than {ZIP_STEEPEST:g} (move the poles apart, or change their \"height\")")
            continue
        line = {"ends": [game_point(a.matrix_world.translation), game_point(b.matrix_world.translation)]}
        if any(abs(h - ZIP_POLE) > 1e-3 for h in heights):
            line["poles"] = [round(h, 2) for h in heights]
        ziplines.append(line)
    for number in sorted(set(found["zip targets"]) - set(found["zips"])):
        problems.append(f"{found['zip targets'][number].name} with no \"zipline {number}\" for the other end of its cable: left out")
    if len(ziplines) > 32:
        fatal.append(f"{len(ziplines)} ziplines: the game has 32 at most")
    armor = [at for _, at in sorted(found["armor"], key=lambda item: item[0])]
    if len(armor) > 32:
        fatal.append(f"{len(armor)} armor spots: the game has 32 at most")

    if not shapes and not ground:
        fatal.append("nothing to stand on: add a mesh, or one named terrain for the ground")
    if not spawns and not conquest:
        fatal.append("no spawn: add one (sidebar > ShitShooter > Spawn)")
    if ground and play is None and not (start or finish):
        problems.append("no play box: the whole of the ground is played in, with a wall nobody sees at its edge (sidebar > ShitShooter > Play area)")
    if mode == "SNIPER":
        if start is not None:
            fatal.append("a sniper map has no start: delete it, or set Made for back to Automatic for a course")
        if finish is None:
            fatal.append("no finish: add one under the platform (sidebar > ShitShooter > Finish); a runner inside it made it")
        if not posts:
            fatal.append("no spawn for the sniper: add one on the platform (sidebar > ShitShooter > Sniper spawn)")
        if len(posts) > 1:
            problems.append(f"{len(posts)} sniper spawns: the sniper comes in at one of them")
    else:
        if (start is None) != (finish is None):
            fatal.append("a course needs both a start and a finish")
        if posts:
            problems.append("sniper spawns do nothing unless the map is made for Sniper (sidebar > Made for)")
    checkpoints = []
    numbers = sorted(found["checkpoints"])
    if numbers and start is None:
        problems.append("checkpoints but no start and finish: not a course, so they do nothing")
    for expected, number in enumerate(numbers, start=1):
        if number != expected:
            fatal.append(f"checkpoint {expected} is missing (they go 1, 2, 3...)")
            break
        if number not in found["respawns"]:
            fatal.append(f"checkpoint {number} has no respawn {number}: where a fall after it puts you")
            continue
        checkpoints.append({"gate": found["checkpoints"][number], "respawn": found["respawns"][number]})
    if start:
        outside = [n for n, m in found["spawns"] if not inside(m["at"], start)]
        if outside:
            problems.append(f"spawns outside the start box (a time trial starts its clock as you leave it): {', '.join(outside)}")
    if 0 < len(spawns) < 16:
        problems.append(f"{len(spawns)} spawns: players beyond that share them")
    for team, base in zip(("blue", "red"), bases):
        if conquest and len(base) < 8:
            problems.append(f"{len(base)} spawns in the {team} base: a team of more than that share them")

    world = context.scene.world
    sky = to_srgb(list(world.color)[:3]) if world else None
    data = {"format": FORMAT, "solids": shapes, "spawns": spawns}
    if sky:
        data["sky"] = sky
    if ground:
        data["terrain"] = ground
    for key, value in (("roads", roads), ("props", props), ("pads", pads), ("ziplines", ziplines), ("armor", armor), ("play", play), ("hill", hill)):
        if value:
            data[key] = value
    if flags:
        data["flags"] = flags
    if all(bases):
        data["bases"] = bases
    light, lamps = lighting(context, problems)
    if light:
        data["light"] = light
    if lamps:
        data["lamps"] = lamps
    for kind in ("mist", "steam"):
        if found[kind]:
            if len(found[kind]) > 16:
                problems.append(f"{len(found[kind])} of {kind}: the game shows the first 16 by name")
            data[kind] = [item for _, item in sorted(found[kind], key=lambda item: item[0])]
    if not any(key in data for key in NEW_IN_2):
        data["format"] = 1
    if mode in ("CONQUEST", "HILL"):
        data["modes"] = [MADE_FOR[mode][0]]
    if mode == "SNIPER":
        data["modes"] = [MADE_FOR[mode][0]]
        data["spawns"] = spawns + posts
        if finish:
            data["finish"] = finish
    elif start and finish:
        data.update(start=start, finish=finish, checkpoints=checkpoints)
        if finish_spawn:
            data["finish_spawn"] = finish_spawn
        if found["kills"]:
            data["kills"] = found["kills"]
    return data, problems, [f for f in fatal if f]


def export(context, path):
    """Writes the map to `path`. Returns (ok, lines to tell)."""
    data, problems, fatal = read_map(context)
    if fatal:
        return False, ["Not exported:"] + fatal + problems
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    return True, [f"Exported {os.path.basename(path)}: {summary(data)}"] + problems


def summary(data):
    """What a map file holds, in a line."""
    parts = [kind_of(data), f"{len(data['solids'])} solids"]
    if "terrain" in data:
        side = (data["terrain"]["size"] - 1) * data["terrain"]["cell"]
        parts.append(f"ground {side:g} m square")
    for key, one in (("props", "model"), ("roads", "road"), ("flags", "flag"), ("pads", "pad"), ("ziplines", "zipline"), ("armor", "armor"), ("checkpoints", "checkpoint")):
        if data.get(key):
            parts.append(f"{len(data[key])} {one}{'' if len(data[key]) == 1 or one == 'armor' else 's'}")
    return ", ".join(parts)


def tell(operator, ok, lines):
    for line in lines[1:]:
        operator.report({"WARNING"}, line)
    operator.report({"INFO"} if ok else {"ERROR"}, lines[0])
    print("\n".join(lines))


# ---------------------------------------------------------------- operators


class EXPORT_OT_shitshooter_map(bpy.types.Operator, ExportHelper):
    """Export the scene as a ShitShooter map, into the game's maps folder"""

    bl_idname = "export_scene.shitshooter_map"
    bl_label = "Export ShitShooter map"
    filename_ext = ".json"
    filter_glob: StringProperty(default="*.json", options={"HIDDEN"})

    def invoke(self, context, event):
        last = context.scene.get("shitshooter_path")
        if last:
            self.filepath = last
        return ExportHelper.invoke(self, context, event)

    def execute(self, context):
        context.scene["shitshooter_path"] = self.filepath
        ok, lines = export(context, self.filepath)
        tell(self, ok, lines)
        return {"FINISHED"} if ok else {"CANCELLED"}


class SHITSHOOTER_OT_export_again(bpy.types.Operator):
    """Export again to the same file: then start a match in the game"""

    bl_idname = "shitshooter.export_again"
    bl_label = "Export again"

    def execute(self, context):
        path = context.scene.get("shitshooter_path")
        if not path:
            return bpy.ops.export_scene.shitshooter_map("INVOKE_DEFAULT")
        ok, lines = export(context, path)
        tell(self, ok, lines)
        return {"FINISHED"} if ok else {"CANCELLED"}


class SHITSHOOTER_OT_check(bpy.types.Operator):
    """Say what the game would make of this scene, without exporting"""

    bl_idname = "shitshooter.check"
    bl_label = "Check map"

    def execute(self, context):
        data, problems, fatal = read_map(context)
        if fatal:
            tell(self, False, ["Cannot be exported:"] + fatal + problems)
        else:
            tell(self, True, [f"Fine: {summary(data)}"] + problems)
        return {"FINISHED"}


def new_empty(context, name, kind, size, location):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = kind
    obj.empty_display_size = size
    obj.location = location
    context.collection.objects.link(obj)
    for other in context.selected_objects:
        other.select_set(False)
    obj.select_set(True)
    context.view_layer.objects.active = obj
    return obj


def next_number(context, word):
    taken = {int(m.group(1)) for o in context.scene.objects if (m := re.match(word + r" ?(\d+)$", base_name(o)))}
    n = 1
    while n in taken:
        n += 1
    return n


class SHITSHOOTER_OT_add_marker(bpy.types.Operator):
    """Add a course marker at the 3D cursor"""

    bl_idname = "shitshooter.add_marker"
    bl_label = "Add marker"
    bl_options = {"REGISTER", "UNDO"}
    what: StringProperty()

    def execute(self, context):
        at = context.scene.cursor.location.copy()
        if self.what == "spawn":
            new_empty(context, "spawn", "ARROWS", 1.0, at)
        elif self.what == "sniper spawn":
            new_empty(context, "spawn sniper", "ARROWS", 1.0, at)
        elif self.what in ("start", "finish", "kill"):
            obj = new_empty(context, self.what, "CUBE", 1.0, at)
            obj.scale = {"start": (6, 6, 2), "finish": (12, 1, 12), "kill": (200, 200, 5)}[self.what]
        elif self.what == "mist":
            obj = new_empty(context, "mist", "CUBE", 1.0, at + Vector((0, 0, 1.5)))
            obj.scale = (10, 10, 1.5)
            obj["density"] = 1.0
            obj.id_properties_ui("density").update(min=0.0, max=20.0, description="How thick the mist is: 1 is light, something 30 m into it a third fainter")
        elif self.what == "steam":
            new_empty(context, "steam", "SPHERE", 1.0, at)
        elif self.what == "flag":
            taken = {m.group(1) for o in context.scene.objects if (m := re.match(r"flag ([a-h])$", base_name(o)))}
            letter = next((c for c in "abcdefgh" if c not in taken), None)
            if letter is None:
                self.report({"ERROR"}, "The game has 8 flags at most (A to H)")
                return {"CANCELLED"}
            # Its holders come in round it; the circle is how far it reaches.
            for k in range(4):
                turn = math.tau * k / 4 + 0.4
                spawn = new_empty(context, f"spawn {letter.upper()}", "ARROWS", 1.0, at + Vector((math.cos(turn) * 9, math.sin(turn) * 9, 0)))
                spawn.rotation_euler = (0, 0, turn + math.pi / 2)
            new_empty(context, f"flag {letter.upper()}", "CIRCLE", 11.0, at).rotation_euler = (math.pi / 2, 0, 0)
        elif self.what in ("spawn blue", "spawn red", "hill", "armor"):
            new_empty(context, self.what, {"hill": "SPHERE", "armor": "PLAIN_AXES"}.get(self.what, "ARROWS"), {"hill": 4.0, "armor": 0.5}.get(self.what, 1.0), at)
        elif self.what == "pad":
            obj = new_empty(context, "pad", "CUBE", 1.0, at)
            obj.scale = (1, 1, 0.1)
            obj["up"] = 4.0
            obj.id_properties_ui("up").update(min=0.5, max=60.0, description="How high it throws you, straight up, in metres")
        elif self.what == "pad to":
            n = next_number(context, "pad")
            target = new_empty(context, f"pad {n} to", "SINGLE_ARROW", 2.0, at + Vector((0, 20, 0)))
            target.rotation_euler = (math.pi, 0, 0)
            obj = new_empty(context, f"pad {n}", "CUBE", 1.0, at)
            obj.scale = (1, 1, 0.1)
            obj["over"] = 3.0
            obj.id_properties_ui("over").update(min=0.5, max=60.0, description="How far above the higher of the pad and where it throws you the throw peaks, in metres")
        elif self.what == "zipline":
            n = next_number(context, "zipline")
            # An arrow as tall as the pole, at each end of the cable.
            for name, where in ((f"zipline {n} to", at + Vector((0, 40, 0))), (f"zipline {n}", at)):
                obj = new_empty(context, name, "SINGLE_ARROW", ZIP_POLE, where)
                obj["height"] = ZIP_POLE
                obj.id_properties_ui("height").update(min=0.0, max=40.0, description="How tall this pole is, in metres: the cable runs from its top. 0: no pole, the cable is fixed right here (to a wall, a roof's edge)")
        elif self.what == "play":
            obj = new_empty(context, "play", "CUBE", 1.0, at)
            obj.scale = (100, 100, 20)
        elif self.what == "checkpoint":
            n = next_number(context, "checkpoint")
            obj = new_empty(context, f"checkpoint {n}", "CUBE", 1.0, at)
            obj.scale = (12, 1, 12)
            respawn = new_empty(context, f"respawn {n}", "ARROWS", 1.0, at + Vector((0, 4, 0)))
            respawn["speed"] = 0.0
            respawn.id_properties_ui("speed").update(min=0.0, max=60.0, description="How fast a fall puts you back on, m/s, facing its Y axis")
        return {"FINISHED"}


class SHITSHOOTER_OT_add_ramp(bpy.types.Operator):
    """Add a surf ramp at the 3D cursor: a ridge (two faces) or a wall
    (one face, on its -X side), running along Y"""

    bl_idname = "shitshooter.add_ramp"
    bl_label = "Add surf ramp"
    bl_options = {"REGISTER", "UNDO"}
    length: FloatProperty(name="Length", default=60.0, min=1.0, unit="LENGTH")
    height: FloatProperty(name="Face height", default=16.0, min=0.5, unit="LENGTH")
    slope: FloatProperty(name="Slope", default=math.radians(55.0), min=math.radians(46.0), max=math.radians(85.0), subtype="ANGLE",
                         description="Steeper than about 45 degrees is surfed")
    one_sided: bpy.props.BoolProperty(name="One face (a wall)", default=False)

    def execute(self, context):
        reach = self.height / math.tan(self.slope)
        if self.one_sided:
            section = [(0, self.height), (-reach, 0), (0, 0)]
        else:
            section = [(0, self.height), (-reach, 0), (reach, 0)]
        verts = [(x, y, z) for y in (0.0, self.length) for (x, z) in section]
        faces = [(0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5), (0, 2, 1), (3, 4, 5)]
        mesh = bpy.data.meshes.new("ramp")
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        obj = bpy.data.objects.new("wall" if self.one_sided else "ramp", mesh)
        obj.location = context.scene.cursor.location
        context.collection.objects.link(obj)
        for other in context.selected_objects:
            other.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


class SHITSHOOTER_OT_add_prop(bpy.types.Operator):
    """Stand one of the game's models at the 3D cursor, linked from the
    library (art/map_props.blend), so it is seen as it is in the game"""

    bl_idname = "shitshooter.add_prop"
    bl_label = "Add a model from the library"
    bl_options = {"REGISTER", "UNDO"}
    model: EnumProperty(name="Model", items=[(name, name.replace("_", " ").capitalize(), "Turns only by quarter turns" if square else "Turns any way") for name, square in PROPS.items()])
    turn: FloatProperty(name="Turn", default=0.0, subtype="ANGLE")

    def execute(self, context):
        at = context.scene.cursor.location
        try:
            obj = prop(self.model, at.x, at.y, at.z, turn=math.degrees(self.turn), collection=context.collection, scene=context.scene)
        except (ValueError, OSError) as err:
            self.report({"ERROR"}, str(err))
            return {"CANCELLED"}
        for other in context.selected_objects:
            other.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


def flatten_under(ground, road, width, ease=4.5):
    """Levels the ground's mesh under a road (its points, Blender's x and y)
    and eases it in either side: across the road the ground is as high as it
    was along its middle, smoothed, so the road climbs gently and does not
    lean. Returns how many corners it moved."""
    made = ground_tree(ground)
    if not made:
        return 0
    tree = made[0]
    down = Vector((0, 0, -1))
    # The road's middle every 2 m, and the ground's height there, smoothed.
    line = []
    for a, b in zip(road, road[1:]):
        a, b = Vector(a), Vector(b)
        pieces = max(1, int(math.ceil((b - a).length / 2.0)))
        line += [a.lerp(b, k / pieces) for k in range(pieces)]
    line.append(Vector(road[-1]))
    raw = []
    for point in line:
        hit = tree.ray_cast(Vector((point.x, point.y, 10000.0)), down)[0]
        raw.append(hit.z if hit is not None else (raw[-1] if raw else 0.0))
    profile = [sum(raw[max(0, k - 4):k + 5]) / len(raw[max(0, k - 4):k + 5]) for k in range(len(raw))]
    inverse = ground.matrix_world.inverted()
    moved = 0
    for vert in ground.data.vertices:
        at = ground.matrix_world @ vert.co
        flat = Vector((at.x, at.y))
        best = (float("inf"), 0.0)
        for k in range(len(line) - 1):
            a, b = line[k], line[k + 1]
            t = min(max((flat - a).dot(b - a) / max((b - a).length_squared, 1e-9), 0.0), 1.0)
            distance = (flat - a.lerp(b, t)).length
            if distance < best[0]:
                best = (distance, profile[k] + (profile[k + 1] - profile[k]) * t)
        weight = 1.0 - smoothstep(width / 2.0 + 0.5, width / 2.0 + 0.5 + ease, best[0])
        if weight > 0.0:
            at.z += (best[1] - at.z) * weight
            vert.co = inverse @ at
            moved += 1
    ground.data.update()
    _TREES.clear()
    return moved


class SHITSHOOTER_OT_flatten_road(bpy.types.Operator):
    """Level the ground under the selected roads (or all of them), easing it
    in either side. The game draws a road over the ground as it is: it does
    not level it"""

    bl_idname = "shitshooter.flatten_road"
    bl_label = "Flatten under road"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        ground = terrain_object(context.scene)
        if ground is None:
            self.report({"ERROR"}, "No ground: a mesh named terrain")
            return {"CANCELLED"}
        if ground.modifiers:
            self.report({"WARNING"}, f"{ground.name} has modifiers: the mesh under them is moved, so apply them first if it does not look right")
        roads = [o for o in context.selected_objects if is_road(o)] or [o for o in context.scene.objects if is_road(o) and o.visible_get()]
        moved = 0
        depsgraph = context.evaluated_depsgraph_get()
        for obj in roads:
            for road in road_of(obj, depsgraph, []):
                moved += flatten_under(ground, [(x, -z) for x, z in road["points"]], road["width"])
        self.report({"INFO"}, f"Levelled the ground under {len(roads)} road(s): {moved} corners moved")
        return {"FINISHED"}


class SHITSHOOTER_OT_add_road(bpy.types.Operator):
    """Add a road at the 3D cursor: a curve named "road", to shape along the
    ground. Its width and whether it is paved are its custom properties"""

    bl_idname = "shitshooter.add_road"
    bl_label = "Add road"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        at = context.scene.cursor.location
        obj = road([(at.x, at.y - 20), (at.x, at.y + 20)], collection=context.collection, scene=context.scene)
        for other in context.selected_objects:
            other.select_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


def road(points, width=6.0, paved=True, collection=None, scene=None):
    """A road along `points` (x, y), for a script: a curve named "road",
    lying on the ground if there is any."""
    scene = scene or bpy.context.scene
    curve = bpy.data.curves.new("road", "CURVE")
    curve.dimensions = "3D"
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, (x, y) in zip(spline.points, points):
        point.co = (x, y, (ground_at(x, y, scene) or 0.0) + 0.05, 1.0)
    obj = bpy.data.objects.new("road", curve)
    obj["width"] = float(width)
    obj["paved"] = bool(paved)
    (collection or scene.collection).objects.link(obj)
    return obj


def remember_placements(scene=None):
    """For a map's script, once everything is where the script has it: notes
    on each object where that is, so `blender/placements.py` can say later
    what was moved by hand in the .blend, and where to."""
    scene = scene or bpy.context.scene
    bpy.context.view_layer.update()
    for obj in scene.objects:
        obj["placed"] = [*obj.location, *obj.rotation_euler, *obj.scale]
    scene["placed"] = "\n".join(sorted(obj.name for obj in scene.objects))


class SHITSHOOTER_PT_panel(bpy.types.Panel):
    bl_label = "ShitShooter map"
    bl_idname = "SHITSHOOTER_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ShitShooter"

    def draw(self, context):
        layout = self.layout
        path = context.scene.get("shitshooter_path")
        col = layout.column(align=True)
        col.operator("shitshooter.export_again", icon="EXPORT", text="Export again" if path else "Export...")
        if path:
            col.label(text=os.path.basename(path))
        col.operator("export_scene.shitshooter_map", text="Export as...")
        layout.operator("shitshooter.check", icon="CHECKMARK")
        layout.prop(context.scene, "shitshooter_mode", text="Made for")
        col = layout.column(align=True)
        col.label(text="Light (the sun is a Sun light)")
        col.prop(context.scene, "shitshooter_ambient")
        col.prop(context.scene, "shitshooter_fog_start")
        col.prop(context.scene, "shitshooter_fog_end")
        col = layout.column(align=True)
        col.label(text="Ground (a mesh named terrain)")
        col.prop(context.scene, "shitshooter_cell")
        col.operator("shitshooter.flatten_road", icon="MOD_SMOOTH")
        box = layout.box()
        box.label(text="Add at the 3D cursor")
        row = box.row(align=True)
        row.operator("shitshooter.add_ramp", text="Ramp").one_sided = False
        row.operator("shitshooter.add_ramp", text="Wall").one_sided = True
        box.operator_menu_enum("shitshooter.add_prop", "model", text="Model from the library", icon="MESH_MONKEY")
        if library_path(context.scene) is None:
            box.label(text="The game's models were not found:", icon="ERROR")
            box.prop(context.scene, "shitshooter_library", text="")
        box.operator("shitshooter.add_road", text="Road")
        mode = made_for(context)
        markers = [("spawn", "Spawn"), ("start", "Start"), ("checkpoint", "Checkpoint"), ("finish", "Finish"), ("kill", "Kill zone")]
        fights = [("flag", "Flag and its spawns"), ("spawn blue", "Blue base spawn"), ("spawn red", "Red base spawn"), ("hill", "Hill"),
                  ("pad", "Jump pad (up)"), ("pad to", "Jump pad (to a place)"), ("zipline", "Zipline"), ("armor", "Armor"), ("play", "Play area")]
        if mode == "SNIPER":
            markers = [("spawn", "Spawn"), ("sniper spawn", "Sniper spawn"), ("finish", "Finish")]
        elif mode in ("CONQUEST", "HILL"):
            markers = [("spawn", "Spawn")] + fights
        else:
            markers += fights
        for what, label in markers + [("mist", "Mist"), ("steam", "Steam vent")]:
            box.operator("shitshooter.add_marker", text=label).what = what


def menu_export(self, context):
    self.layout.operator(EXPORT_OT_shitshooter_map.bl_idname, text="ShitShooter map (.json)")


CLASSES = (
    EXPORT_OT_shitshooter_map,
    SHITSHOOTER_OT_export_again,
    SHITSHOOTER_OT_check,
    SHITSHOOTER_OT_add_marker,
    SHITSHOOTER_OT_add_ramp,
    SHITSHOOTER_OT_add_prop,
    SHITSHOOTER_OT_add_road,
    SHITSHOOTER_OT_flatten_road,
    SHITSHOOTER_PT_panel,
)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.Scene.shitshooter_mode = EnumProperty(
        name="Made for",
        description="The game mode this map is made for",
        items=[
            ("AUTO", "Automatic", "A course (race and time trial) if it has a start and a finish; else free for all and team deathmatch, and conquest and king of the hill if it has what they need"),
            ("SNIPER", "Sniper", "One sniper on a platform, everybody else running for the finish under it"),
            ("CONQUEST", "Conquest", "Two teams, each with a base, fighting over the flags between them"),
            ("HILL", "King of the hill", "Two teams fighting over one zone to hold"),
        ],
        default="AUTO",
    )
    bpy.types.Scene.shitshooter_ambient = FloatProperty(
        name="Ambient light",
        description="The light that is everywhere, in the shadows too: 480 by day, 100 to 200 for a night",
        default=AMBIENT, min=0.0, soft_max=1000.0,
    )
    bpy.types.Scene.shitshooter_fog_start = FloatProperty(
        name="Fog from", description="How far away the fog starts", default=0.0, min=0.0, unit="LENGTH",
    )
    bpy.types.Scene.shitshooter_fog_end = FloatProperty(
        name="Fog to", description="How far away nothing shows through the fog any more. 0: the game sets the fog by the map's size",
        default=0.0, min=0.0, unit="LENGTH",
    )
    bpy.types.Scene.shitshooter_cell = FloatProperty(
        name="Ground grid", description="How far apart the corners of the game's ground are: the mesh named terrain is sampled on a grid this fine. 2 m is the built-in maps'",
        default=CELL, min=0.5, max=16.0, unit="LENGTH",
    )
    bpy.types.Scene.shitshooter_library = StringProperty(
        name="Models", description="The game's models: art/map_props.blend in the game's repository", subtype="FILE_PATH",
    )
    bpy.types.TOPBAR_MT_file_export.append(menu_export)


def unregister():
    bpy.types.TOPBAR_MT_file_export.remove(menu_export)
    del bpy.types.Scene.shitshooter_mode
    del bpy.types.Scene.shitshooter_ambient
    del bpy.types.Scene.shitshooter_fog_start
    del bpy.types.Scene.shitshooter_fog_end
    del bpy.types.Scene.shitshooter_cell
    del bpy.types.Scene.shitshooter_library
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
