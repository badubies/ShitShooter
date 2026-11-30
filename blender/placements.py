"""Says what was moved by hand in a map's .blend since its script built it:
each thing that is somewhere else now, and where, so the script's numbers
can be made to match before it is run again (running a map's script puts
everything back where the script has it).

A script notes where it put everything by calling
`shitshooter_maps.remember_placements()` before it saves. Places are
Blender's x, y, z, and turns are degrees about Z.

Run with:
blender --background <map>.blend --python blender/placements.py
"""
import math
import sys

import bpy

scene = bpy.context.scene
names = scene.get("placed")
if names is None:
    print(f"[placements] {bpy.data.filepath}: its script did not note where it put things (shitshooter_maps.remember_placements), so there is nothing to tell by")
    sys.exit(1)


def near(a, b, by):
    return all(abs(x - y) <= by for x, y in zip(a, b))


def spot(v):
    return "(" + ", ".join(f"{x:.2f}".rstrip("0").rstrip(".") for x in v) + ")"


def turns(v):
    return "(" + ", ".join(f"{math.degrees(x):.1f}".rstrip("0").rstrip(".") for x in v) + ")"


moved, added = [], []
for obj in sorted(scene.objects, key=lambda o: o.name):
    was = obj.get("placed")
    if was is None:
        added.append(f"  {obj.name} ({obj.type.lower()}) at {spot(obj.location)}")
        continue
    was = list(was)
    changes = []
    if not near(obj.location, was[0:3], 0.005):
        changes.append(f"moved from {spot(was[0:3])} to {spot(obj.location)}")
    if not near(obj.rotation_euler, was[3:6], math.radians(0.05)):
        changes.append(f"turned from {turns(was[3:6])} to {turns(obj.rotation_euler)} degrees")
    if not near(obj.scale, was[6:9], 0.001):
        changes.append(f"scaled from {spot(was[6:9])} to {spot(obj.scale)}")
    if changes:
        moved.append(f"  {obj.name}: " + "; ".join(changes))
gone = sorted(set(names.split("\n")) - {obj.name for obj in scene.objects})

print(f"[placements] {bpy.data.filepath}")
for title, lines in (("Moved", moved), ("Added by hand", added), ("Deleted", [f"  {name}" for name in gone])):
    if lines:
        print(f"{title} ({len(lines)}):")
        print("\n".join(lines))
if not (moved or added or gone):
    print("Everything is where the script put it.")
else:
    print("Not told: a mesh edited in place, a material, a light's strength. Those are for the script too.")
