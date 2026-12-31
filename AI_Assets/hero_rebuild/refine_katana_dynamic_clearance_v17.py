"""Refine v16 dynamic clearance with small cloth and left-arm accommodations."""
from pathlib import Path
import json
import math
import bpy
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v16.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_KatanaClear_v17.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v17"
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

# Additional medial fabric clearance around the handle and guard only. The
# spatial x limit excludes the actual resting hand and wrist surface.
to_local = rig.data.bones["weapon_sword"].matrix_local.inverted()
from_local = rig.data.bones["weapon_sword"].matrix_local.copy()
changed = []
for vertex in body.data.vertices:
    p = vertex.co
    if not (0.055 < p.x < 0.325 and -0.38 < p.y < 0.08 and 0.84 < p.z < 1.13):
        continue
    local = to_local @ p
    volumes = []
    if -0.31 < local.y < -0.008:
        volumes.append((0.060, 0.065))
    if -0.020 < local.y < 0.040:
        volumes.append((0.082, 0.075))
    candidates = []
    for radius_x, radius_z in volumes:
        level = math.sqrt((local.x / radius_x) ** 2 + (local.z / radius_z) ** 2)
        if level >= 1.0:
            continue
        target_x = -radius_x * 1.03
        delta_local = Vector((target_x - local.x, 0, 0))
        delta = from_local.to_3x3() @ delta_local
        if delta.length <= 0.035:
            candidates.append(delta)
    if candidates:
        delta = max(candidates, key=lambda value: value.length)
        vertex.co += delta
        changed.append((vertex.index, delta.length))
body.data.update()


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
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)
    rig.animation_data_create()
    rig.animation_data.action = action
    try:
        rig.animation_data.action_slot = action.slots[0]
    except Exception:
        pass


def bake_left_arm(action_name, end, yaw_degrees, outward_degrees, airborne):
    action = bpy.data.actions[action_name]
    activate(action)
    for frame in range(1, end + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        weight = math.sin(math.pi * (frame - 1) / (end - 1)) if airborne else 1.0
        weight = max(0.0, weight) ** 1.15 if airborne else weight
        pose = rig.pose.bones["upperarm_l"]
        current = pose.matrix.copy()
        offset = (Quaternion(Vector((0, 0, 1)), math.radians(yaw_degrees * weight))
                  @ Quaternion(Vector((0, 1, 0)), math.radians(-outward_degrees * weight)))
        desired = Matrix.Translation(current.translation) @ offset.to_matrix().to_4x4() @ current.to_3x3().to_4x4()
        pose.matrix = desired
        pose.keyframe_insert(data_path="rotation_quaternion", frame=frame, group="upperarm_l")
    prefix = 'pose.bones["upperarm_l"].rotation_quaternion'
    for curve in action_curves(action):
        if curve.data_path == prefix:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"


bake_left_arm("A_Hero_Run", 25, 2.0, 5.0, False)
bake_left_arm("A_Hero_Jump", 36, 5.0, 12.0, True)
activate(bpy.data.actions["A_Hero_Idle_Breath"])
scene.frame_set(1)
bpy.context.view_layer.update()
settings = {
    "source": str(SOURCE),
    "output": str(OUTPUT),
    "additional_fabric_vertices": len(changed),
    "additional_fabric_max_displacement_m": max((value for _, value in changed), default=0.0),
    "run_left_upperarm_world_offset_deg": {"yaw_z": 2.0, "outward_y": -5.0},
    "jump_left_upperarm_peak_world_offset_deg": {"yaw_z": 5.0, "outward_y": -12.0, "weight": "sin(pi*t)^1.15; zero at start/end"},
    "idle_and_other_bones_unchanged": True,
    "katana_dimensions_preserved": True,
}
text = bpy.data.texts.get("KATANA_DYNAMIC_CLEARANCE.json") or bpy.data.texts.new("KATANA_DYNAMIC_CLEARANCE.json")
text.clear()
text.write(json.dumps(settings, indent=2))
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
path = OUT / "dynamic_clearance_authoring.json"
path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(path), "fabricVertices": len(changed)}, ensure_ascii=False))
