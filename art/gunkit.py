"""What the scripts of the variant guns share: building a gun out of meshes
laid out in true millimetres, and saving and exporting it as the game wants
it (see rifle.py for the rules: metres, barrel along -Y in Blender, -Z in the
file, `size` long, centred). The first gun of each class has a script of its
own that does all of this itself; the variations on it are built with this.

A script starts with `kit = Kit("Harrier", length, true_length)`, lays its
parts out with `Part`s in true millimetres (X right, Y forward along the
barrel, Z up), and ends with `kit.finish(root, "harrier")`.
"""
import math

import bmesh
import bpy
from mathutils import Vector

# Set by `Kit`: game metres per layout millimetre.
MM = 0.001
COLLECTION = None


class Kit:
    def __init__(self, name, length, true_length):
        global MM, COLLECTION
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.name = name
        self.length = length
        self.scale = length / true_length
        MM = 0.001 * self.scale
        COLLECTION = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(COLLECTION)

    def material(self, part, linear, roughness=0.5, emission=None, strength=1.0):
        """Plain, not metallic, like the other weapons (colours are linear)."""
        mat = bpy.data.materials.new(f"{self.name}_{part}")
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

    def finish(self, root, file_name):
        """Centres the gun on its origin, checks its length, and saves
        art/<file_name>.blend and assets/models/weapons/<file_name>.glb."""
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
        print(f"{file_name}: {size.x:.1f} wide, {size.z:.1f} high, {size.y:.1f} long "
              f"(game mm, x{self.scale:.3f} of true size)")
        assert abs(size.y - self.length) < 0.05, f"{file_name} is {size.y:.2f} mm long, not {self.length}"
        bpy.ops.wm.save_as_mainfile(filepath=f"{root}/art/{file_name}.blend")
        bpy.ops.export_scene.gltf(
            filepath=f"{root}/assets/models/weapons/{file_name}.glb", export_format="GLB", export_yup=True,
            export_apply=True
        )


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

    def ring(self, axis, centre, inner, outer, a0, a1, mat, segments=24):
        """A flat ring across `axis`, from `a0` to `a1` along it."""
        a, b = circle(centre, inner, segments), circle(centre, outer, segments)
        for i in range(segments):
            j = (i + 1) % segments
            self.prism(axis, [a[i], b[i], b[j], a[j]], a0, a1, mat)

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

    def tube(self, radius, bore, y0, y1, depth, z, mat, segments=20, x=0.0):
        """A barrel along Y: solid at `y0`, open at `y1`, its bore `depth` deep."""
        rim = lambda r, y: [self.vert((x + a, y, zz)) for a, zz in circle((0.0, z), r, segments)]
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


def place_mm(obj, origin, parent=None, rotation=(0.0, 0.0, 0.0)):
    place(obj, Vector(origin) * MM, parent, rotation)


def empty(name, at, parent=None, rotation=(0.0, 0.0, 0.0), scale=1.0):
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


def bake(obj):
    """Applies its modifiers to its mesh."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
    old = obj.data
    obj.modifiers.clear()
    obj.data = mesh
    mesh.name = obj.name
    bpy.data.meshes.remove(old)


def boolean(obj, cutter, operation="DIFFERENCE"):
    modifier = obj.modifiers.new(cutter.name, "BOOLEAN")
    modifier.object = cutter
    modifier.operation = operation
    modifier.solver = "EXACT"
    # A part is often several solids that overlap, as is a cutter.
    modifier.use_self = True
    modifier.use_hole_tolerant = True
    bake(obj)
    bpy.data.objects.remove(cutter)


def rail(part, y0, y1, top, rail_top, mat, half=9.0):
    """A sight rail along the top from `y0` to `y1`: a core with cross ridges,
    the sights' clamps' width, standing on `top`."""
    part.box(-half + 2.0, half - 2.0, y0, y1, top - 0.5, rail_top - 1.0, mat)
    ridge = [(-half + 1.0, top - 0.5), (half - 1.0, top - 0.5), (half - 1.0, top + 2.0), (half + 1.5, top + 4.5),
             (half + 1.5, top + 5.5), (half, rail_top), (-half, rail_top), (-half - 1.5, top + 5.5),
             (-half - 1.5, top + 4.5), (-half + 1.0, top + 2.0)]
    y = y0
    while y + 5.2 <= y1:
        part.prism("y", ridge, y, y + 5.2, mat)
        y += 10.0


def ghost_ring(part, y, base_z, line_z, aperture, ring, mat, wings=True, base_half=10.0):
    """A rear sight: an aperture ring centred on the sight line at `line_z`, on
    a thin stem from a base clamped at `base_z`, with low wings either side."""
    part.box(-base_half, base_half, y - 6.0, y + 10.0, base_z, base_z + 4.0, mat)
    part.box(-3.0, 3.0, y - 1.0, y + 3.5, base_z + 3.5, line_z - ring + 0.5, mat)
    part.ring("y", (0.0, line_z), aperture, ring, y, y + 2.5, mat)
    if wings:
        for side in (-1.0, 1.0):
            part.prism("y", [(side * (base_half - 0.5), base_z + 3.5), (side * (base_half + 1.5), base_z + 3.5),
                             (side * (base_half + 1.5), line_z - 6.0), (side * (base_half - 0.5), line_z - 4.5)],
                       y - 4.0, y + 8.0, mat)


def post(part, y0, y1, base_z, line_z, half_width, ears_x, mat, dot, dot_radius=2.1):
    """A front sight: a post whose top is on the sight line, an orange dot on
    its back, between two guard ears `ears_x` (inner, outer) out from the middle."""
    part.box(-ears_x[1] - 1.5, ears_x[1] + 1.5, y0 - 9.0, y1 + 8.0, base_z, base_z + 4.0, mat)
    part.prism("x", [(y0, base_z + 3.5), (y1, base_z + 3.5), (y1, line_z - 2.5), (y0 + 2.5, line_z), (y0, line_z)],
               -half_width, half_width, mat)
    part.cylinder("y", dot_radius, (0.0, line_z - 0.5 - dot_radius), y0 - 0.15, y0 + 0.2, dot, segments=12)
    for side in (-1.0, 1.0):
        part.prism("x", [(y0 - 7.0, base_z + 3.5), (y1 + 6.0, base_z + 3.5), (y1 + 6.0, line_z - 2.0),
                         (y1 + 1.0, line_z + 2.5), (y0 - 2.0, line_z + 2.5), (y0 - 7.0, line_z - 1.0)],
                   *sorted((side * ears_x[0], side * ears_x[1])), mat)
