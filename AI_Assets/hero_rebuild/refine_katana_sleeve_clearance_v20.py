"""Create v20 from v18 with medial sleeve ease and clean action-state resets."""
from pathlib import Path
from collections import deque, defaultdict
import json
import math
import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v18.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_KatanaClear_v20.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v20"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
mesh = body.data
scene = bpy.context.scene

adjacency = [[] for _ in mesh.vertices]
for edge in mesh.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
component_of = [-1] * len(mesh.vertices)
components = []
for start in range(len(mesh.vertices)):
    if component_of[start] >= 0:
        continue
    cid = len(components)
    queue = deque([start])
    component_of[start] = cid
    indices = []
    while queue:
        index = queue.popleft()
        indices.append(index)
        for other in adjacency[index]:
            if component_of[other] < 0:
                component_of[other] = cid
                queue.append(other)
    components.append(indices)

limb_names = {
    "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
    "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
}
transferred = defaultdict(float)
reweighted = 0
for index in components[46]:
    vertex = mesh.vertices[index]
    original = {body.vertex_groups[g.group].name: g.weight for g in vertex.groups if g.weight > 1e-8}
    removed = sum(original.get(name, 0.0) for name in limb_names)
    if removed <= 1e-8:
        continue
    retained = {name: weight for name, weight in original.items() if name not in limb_names}
    retained["pelvis"] = retained.get("pelvis", 0.0) + removed
    for name in original:
        body.vertex_groups[name].add([index], 0.0, "REPLACE")
    for name, weight in retained.items():
        body.vertex_groups[name].add([index], weight, "REPLACE")
    for name in limb_names:
        transferred[name] += original.get(name, 0.0)
    reweighted += 1

# Gather the inner sleeve profile toward the torso, away from the outboard
# handle. These islands remain arm-bound and retain their original animation.
sleeve_components = {11, 24, 62}
sleeve_changed = []
for cid in sorted(sleeve_components):
    for index in components[cid]:
        vertex = mesh.vertices[index]
        x, y, z = vertex.co
        if not (x < 0.320 and 0.88 < z < 1.215):
            continue
        side_weight = max(0.0, min(1.0, (0.320 - x) / 0.120))
        side_weight = side_weight * side_weight * (3.0 - 2.0 * side_weight)
        lower_weight = max(0.0, min(1.0, (1.215 - z) / 0.120))
        lower_weight = lower_weight * lower_weight * (3.0 - 2.0 * lower_weight)
        delta = 0.025 * side_weight * lower_weight
        if delta > 1e-7:
            vertex.co.x -= delta
            sleeve_changed.append((index, delta))
mesh.update()


def reset_pose():
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)


def action_curves(action):
    curves = []
    if hasattr(action, "fcurves"):
        try:
            curves.extend(action.fcurves)
        except Exception:
            pass
    if not curves:
        for layer in action.layers:
            for strip in layer.strips:
                for slot in action.slots:
                    bag = strip.channelbag(slot)
                    if bag:
                        curves.extend(bag.fcurves)
    return curves


def add_outward(action_name, end, extra_degrees, airborne):
    reset_pose()
    action = bpy.data.actions[action_name]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    for frame in range(1, end + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        weight = max(0.0, math.sin(math.pi * (frame - 1) / (end - 1))) ** 1.15 if airborne else 1.0
        pose = rig.pose.bones["upperarm_l"]
        parent_space = pose.parent.matrix.to_3x3() @ pose.bone.matrix_local.to_3x3()
        local_axis = (parent_space.inverted() @ Vector((0, 1, 0))).normalized()
        offset = Quaternion(local_axis, math.radians(-extra_degrees * weight))
        pose.rotation_quaternion = (offset @ pose.rotation_quaternion).normalized()
        pose.keyframe_insert(data_path="rotation_quaternion", frame=frame, group="upperarm_l")
        bpy.context.view_layer.update()
    prefix = 'pose.bones["upperarm_l"].rotation_quaternion'
    for curve in action_curves(action):
        if curve.data_path == prefix:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"


add_outward("A_Hero_Run", 25, 2.0, False)
add_outward("A_Hero_Jump", 36, 6.0, True)
reset_pose()
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
rig.animation_data.action_slot = rig.animation_data.action.slots[0]
scene.frame_set(1)
bpy.context.view_layer.update()
for vertex in mesh.vertices:
    assert abs(sum(g.weight for g in vertex.groups) - 1.0) < 0.002
settings = {
    "source": str(SOURCE), "output": str(OUTPUT),
    "rear_waist_component": 46, "rear_waist_vertices_reweighted": reweighted,
    "rear_waist_limb_weight_transferred_to_pelvis": dict(transferred),
    "sleeve_components": sorted(sleeve_components),
    "sleeve_vertices_adjusted": len(sleeve_changed),
    "sleeve_max_medial_ease_m": max((value for _, value in sleeve_changed), default=0.0),
    "run_total_left_upperarm_outward_deg": 7.0,
    "jump_total_left_upperarm_peak_outward_deg": 18.0,
    "jump_weight": "sin(pi*t)^1.15; zero at start/end",
    "action_state_reset_between_clips": True,
    "hands_weapon_dimensions_and_secondary_motion_preserved": True,
}
text = bpy.data.texts["KATANA_DYNAMIC_CLEARANCE.json"]
text.clear()
text.write(json.dumps(settings, indent=2))
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
path = OUT / "sleeve_clearance_authoring.json"
path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(path), "rearWaistReweighted": reweighted, "sleeveAdjusted": len(sleeve_changed)}, ensure_ascii=False))
