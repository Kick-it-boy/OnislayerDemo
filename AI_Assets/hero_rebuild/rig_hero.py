"""Build a humanoid rig for the existing hero and bind its existing mesh.

Loads OniHero_Rebuilt_v01_final.blend through the Blender CLI. The input project
is never saved over. Automatic bone-heat weights are preferred; a bounded
segment-distance fallback is available if Blender cannot solve the open mesh.
"""
from pathlib import Path
import json
import math

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "OniHero_Rebuilt_Rigged_v02.blend"
REPORT = ROOT / "rigging_report_v02.json"
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")

mesh = next((obj for obj in bpy.context.scene.objects if obj.type == "MESH" and obj.name.startswith("node_")), None)
if mesh is None:
    raise RuntimeError("The generated hero surface was not found")
root = bpy.data.objects.get("OniHero_Root")

# Bake the previous import root into the existing mesh so the rig and vertices
# share a metre-scale, Z-up, front=-Y coordinate system.
world = mesh.matrix_world.copy()
mesh.parent = None
mesh.matrix_world = Matrix.Identity(4)
mesh.data.transform(world)
mesh.name = "Hero_Surface"
if root is not None and not root.children:
    bpy.data.objects.remove(root, do_unlink=True)
bpy.context.view_layer.update()

arm_data = bpy.data.armatures.new("Hero_Humanoid")
rig = bpy.data.objects.new("Hero_Rig", arm_data)
bpy.context.scene.collection.objects.link(rig)
rig.show_in_front = True
arm_data.display_type = "STICK"
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")

bones = {}


def bone(name, head, tail, parent=None, deform=True):
    item = arm_data.edit_bones.new(name)
    item.head = head
    item.tail = tail
    item.use_deform = deform
    if parent:
        item.parent = bones[parent]
    bones[name] = item
    return item


bone("root", (0, 0, 0), (0, 0, 0.15), deform=False)
bone("pelvis", (0, 0, 0.94), (0, 0, 1.05), "root")
bone("spine_01", (0, 0, 1.04), (0, 0, 1.22), "pelvis")
bone("spine_02", (0, 0, 1.22), (0, 0, 1.44), "spine_01")
bone("neck_01", (0, -0.005, 1.46), (0, -0.015, 1.58), "spine_02")
bone("head", (0, -0.015, 1.58), (0, -0.020, 1.79), "neck_01")

for suffix, side in (("_l", 1.0), ("_r", -1.0)):
    bone("clavicle" + suffix, (0, 0, 1.43), (side * 0.22, 0, 1.46), "spine_02")
    bone("upperarm" + suffix, (side * 0.22, 0, 1.46), (side * 0.34, -0.015, 1.17), "clavicle" + suffix)
    bone("lowerarm" + suffix, (side * 0.34, -0.015, 1.17), (side * 0.375, -0.035, 0.91), "upperarm" + suffix)
    bone("hand" + suffix, (side * 0.375, -0.035, 0.91), (side * 0.385, -0.050, 0.75), "lowerarm" + suffix)
    bone("thigh" + suffix, (side * 0.10, 0, 0.94), (side * 0.145, -0.015, 0.54), "pelvis")
    bone("calf" + suffix, (side * 0.145, -0.015, 0.54), (side * 0.165, 0, 0.13), "thigh" + suffix)
    bone("foot" + suffix, (side * 0.165, 0, 0.13), (side * 0.165, -0.19, 0.06), "calf" + suffix)
    bone("ball" + suffix, (side * 0.165, -0.09, 0.065), (side * 0.165, -0.205, 0.055), "foot" + suffix)

bpy.ops.object.mode_set(mode="OBJECT")
for pose_bone in rig.pose.bones:
    pose_bone.rotation_mode = "QUATERNION"

bpy.ops.object.select_all(action="DESELECT")
mesh.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
method = "bone_heat"
error = None
try:
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
except Exception as exc:
    error = str(exc)
    method = "segment_distance_fallback"
    mesh.parent = rig
    mesh.modifiers.clear()
    for group in list(mesh.vertex_groups):
        mesh.vertex_groups.remove(group)
    modifier = mesh.modifiers.new("Hero_Deform", "ARMATURE")
    modifier.object = rig
    modifier.use_deform_preserve_volume = True

# Ensure the expected modifier exists and preserve volume for cloth and hair.
modifiers = [item for item in mesh.modifiers if item.type == "ARMATURE"]
if not modifiers:
    modifier = mesh.modifiers.new("Hero_Deform", "ARMATURE")
    modifiers = [modifier]
for modifier in modifiers:
    modifier.object = rig
    modifier.use_deform_preserve_volume = True

segments = []
for item in arm_data.bones:
    if item.use_deform:
        segments.append((item.name, item.head_local.copy(), item.tail_local.copy()))


def distance_to_segment(point, start, end):
    direction = end - start
    length_squared = direction.length_squared
    if length_squared <= 1e-12:
        return (point - start).length
    t = max(0.0, min(1.0, (point - start).dot(direction) / length_squared))
    return (point - (start + direction * t)).length


def fallback_weights():
    groups = {name: mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name) for name, _, _ in segments}
    for vertex in mesh.data.vertices:
        point = vertex.co
        ranked = sorted((distance_to_segment(point, start, end), name) for name, start, end in segments)[:3]
        weights = [1.0 / max(distance, 0.012) ** 4 for distance, _ in ranked]
        total = sum(weights)
        for (_, name), weight in zip(ranked, weights):
            groups[name].add([vertex.index], weight / total, "REPLACE")


if method == "segment_distance_fallback":
    fallback_weights()

bpy.context.view_layer.update()
zero_weight = []
weight_sum_errors = 0
for vertex in mesh.data.vertices:
    total = sum(group.weight for group in vertex.groups)
    if total < 1e-6:
        zero_weight.append(vertex.index)
    elif abs(total - 1.0) > 0.02:
        weight_sum_errors += 1

if len(zero_weight) > len(mesh.data.vertices) * 0.05:
    # Blender can report bone-heat failure only through a warning. Treat a
    # mostly unweighted result as failure and smoothly weight the whole mesh.
    method = "segment_distance_fallback_after_bone_heat"
    error = f"Bone heat left {len(zero_weight)} of {len(mesh.data.vertices)} vertices unweighted"
    for group in list(mesh.vertex_groups):
        mesh.vertex_groups.remove(group)
    fallback_weights()
    zero_weight = []
    weight_sum_errors = 0
    for vertex in mesh.data.vertices:
        total = sum(group.weight for group in vertex.groups)
        if total < 1e-6:
            zero_weight.append(vertex.index)
        elif abs(total - 1.0) > 0.02:
            weight_sum_errors += 1

if zero_weight:
    groups = {name: mesh.vertex_groups.get(name) or mesh.vertex_groups.new(name=name) for name, _, _ in segments}
    for index in zero_weight:
        vertex = mesh.data.vertices[index]
        name, start, end = min(segments, key=lambda item: distance_to_segment(vertex.co, item[1], item[2]))
        groups[name].add([index], 1.0, "REPLACE")

report = {
    "input_blend": str(Path(bpy.data.filepath)),
    "output_blend": str(OUTPUT),
    "mesh": mesh.name,
    "vertices": len(mesh.data.vertices),
    "triangles": sum(len(poly.vertices) - 2 for poly in mesh.data.polygons),
    "bones": [{"name": item.name, "parent": item.parent.name if item.parent else None, "deform": item.use_deform} for item in arm_data.bones],
    "weighting_method": method,
    "bone_heat_error": error,
    "zero_weight_vertices_repaired": len(zero_weight),
    "weight_sum_errors": weight_sum_errors,
    "vertex_groups": [group.name for group in mesh.vertex_groups],
    "armature_modifiers": len(modifiers),
    "front_axis": "-Y",
    "units": "metres",
}
REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "weightingMethod": method, "zeroWeightRepaired": len(zero_weight), "weightSumErrors": weight_sum_errors, "boneCount": len(arm_data.bones)}, ensure_ascii=False))
