"""Repair coat-only limb weights and add local left-arm katana clearance.

Input is v16; rest geometry, weapon proportions and all unrelated body channels
are preserved. The result is always saved as a new v18 blend.
"""
from pathlib import Path
from collections import deque, defaultdict
import json
import math
import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v16.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_KatanaClear_v18.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v18"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects["Hero_Rig"]
body = bpy.data.objects["Hero_Surface"]
sword = bpy.data.objects["Hero_Sword"]
scabbard = bpy.data.objects["Hero_Scabbard"]
scene = bpy.context.scene
assert len(rig.data.bones) == 45
assert len(body.data.vertices) == 18834

# These disconnected islands are the four visually verified coat panels from
# the secondary-motion pass, not hands or sleeves. Preserve their spring-bone
# weights while transferring erroneous primary limb influence to the pelvis.
adjacency = [[] for _ in body.data.vertices]
for edge in body.data.edges:
    a, b = edge.vertices
    adjacency[a].append(b)
    adjacency[b].append(a)
component_of = [-1] * len(body.data.vertices)
components = []
for start in range(len(body.data.vertices)):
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
coat_components = {21, 40, 91, 117}
limb_names = {
    "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
    "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    "thigh_l", "calf_l", "foot_l", "ball_l",
    "thigh_r", "calf_r", "foot_r", "ball_r",
}
transferred = defaultdict(float)
changed_vertices = 0
component_report = {}
pelvis_group = body.vertex_groups["pelvis"].index
for cid in sorted(coat_components):
    indices = components[cid]
    component_changed = 0
    component_transferred = 0.0
    for index in indices:
        vertex = body.data.vertices[index]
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
        assert abs(sum(g.weight for g in vertex.groups) - 1.0) < 1e-6
        changed_vertices += 1
        component_changed += 1
        component_transferred += removed
        for name in limb_names:
            transferred[name] += original.get(name, 0.0)
    component_report[str(cid)] = {
        "vertices": len(indices), "changed": component_changed,
        "transferred_weight_sum": component_transferred,
        "bounds_min": [min(body.data.vertices[i].co[a] for i in indices) for a in range(3)],
        "bounds_max": [max(body.data.vertices[i].co[a] for i in indices) for a in range(3)],
    }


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


def activate(action):
    rig.animation_data_create()
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]


def bake_left_arm(action_name, end, outward_degrees, airborne):
    action = bpy.data.actions[action_name]
    activate(action)
    for frame in range(1, end + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        weight = max(0.0, math.sin(math.pi * (frame - 1) / (end - 1))) ** 1.15 if airborne else 1.0
        pose = rig.pose.bones["upperarm_l"]
        # Convert the desired armature-space outward axis to the bone's current
        # parent-relative basis. Pre-multiplication adds only local abduction;
        # the existing forward/back swing quaternion is retained.
        current_parent_space = pose.parent.matrix.to_3x3() @ pose.bone.matrix_local.to_3x3()
        local_axis = (current_parent_space.inverted() @ Vector((0, 1, 0))).normalized()
        offset = Quaternion(local_axis, math.radians(-outward_degrees * weight))
        pose.rotation_quaternion = (offset @ pose.rotation_quaternion).normalized()
        pose.keyframe_insert(data_path="rotation_quaternion", frame=frame, group="upperarm_l")
        bpy.context.view_layer.update()
    prefix = 'pose.bones["upperarm_l"].rotation_quaternion'
    for curve in action_curves(action):
        if curve.data_path == prefix:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"


bake_left_arm("A_Hero_Run", 25, 5.0, False)
bake_left_arm("A_Hero_Jump", 36, 12.0, True)
activate(bpy.data.actions["A_Hero_Idle_Breath"])
scene.frame_set(1)
bpy.context.view_layer.update()

for obj in (sword, scabbard):
    for vertex in obj.data.vertices:
        assert len(vertex.groups) == 1 and abs(vertex.groups[0].weight - 1.0) < 1e-6
for vertex in body.data.vertices:
    assert abs(sum(g.weight for g in vertex.groups) - 1.0) < 0.002
settings = {
    "source": str(SOURCE),
    "output": str(OUTPUT),
    "coat_components": component_report,
    "coat_vertices_reweighted": changed_vertices,
    "limb_weight_transferred_to_pelvis": dict(transferred),
    "spring_secondary_weights_preserved_and_normalized": True,
    "run_left_upperarm_outward_deg": 5.0,
    "jump_left_upperarm_peak_outward_deg": 12.0,
    "jump_offset_weight": "sin(pi*t)^1.15; zero at start/end",
    "rotation_method": "Parent-relative local quaternion pre-multiplication; original arm swing retained",
    "rest_geometry_and_katana_dimensions_preserved": True,
}
text = bpy.data.texts.get("KATANA_DYNAMIC_CLEARANCE.json") or bpy.data.texts.new("KATANA_DYNAMIC_CLEARANCE.json")
text.clear()
text.write(json.dumps(settings, indent=2))
body["left_waist_fabric_clearance"] = "Coat-only limb influence transferred to pelvis; spring-lag bones retained; dynamic left-arm abduction"
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
path = OUT / "dynamic_clearance_authoring.json"
path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(path), "reweightedCoatVertices": changed_vertices}, ensure_ascii=False))
