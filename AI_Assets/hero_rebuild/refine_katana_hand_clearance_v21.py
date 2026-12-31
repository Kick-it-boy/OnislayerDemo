"""Add small baseline arm clearance for residual hand/scabbard contacts."""
from pathlib import Path
import json
import math
import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v20.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_KatanaClear_v21.blend"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v21"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects["Hero_Rig"]
scene = bpy.context.scene


def reset_pose():
    for pose in rig.pose.bones:
        pose.location = (0, 0, 0)
        pose.rotation_quaternion = Quaternion()
        pose.scale = (1, 1, 1)


def curves(action):
    result = []
    for layer in action.layers:
        for strip in layer.strips:
            for slot in action.slots:
                bag = strip.channelbag(slot)
                if bag:
                    result.extend(bag.fcurves)
    return result


def add_baseline(name, end, degrees):
    reset_pose()
    action = bpy.data.actions[name]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    for frame in range(1, end + 1):
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        pose = rig.pose.bones["upperarm_l"]
        parent_space = pose.parent.matrix.to_3x3() @ pose.bone.matrix_local.to_3x3()
        local_axis = (parent_space.inverted() @ Vector((0, 1, 0))).normalized()
        offset = Quaternion(local_axis, math.radians(-degrees))
        pose.rotation_quaternion = (offset @ pose.rotation_quaternion).normalized()
        pose.keyframe_insert(data_path="rotation_quaternion", frame=frame, group="upperarm_l")
        bpy.context.view_layer.update()
    prefix = 'pose.bones["upperarm_l"].rotation_quaternion'
    for curve in curves(action):
        if curve.data_path == prefix:
            for key in curve.keyframe_points:
                key.interpolation = "LINEAR"


add_baseline("A_Hero_Run", 25, 3.0)
add_baseline("A_Hero_Jump", 36, 6.0)
reset_pose()
rig.animation_data.action = bpy.data.actions["A_Hero_Idle_Breath"]
rig.animation_data.action_slot = rig.animation_data.action.slots[0]
scene.frame_set(1)
bpy.context.view_layer.update()
settings = {
    "source": str(SOURCE), "output": str(OUTPUT),
    "run_total_left_upperarm_outward_deg": 10.0,
    "jump_left_upperarm_baseline_outward_deg": 6.0,
    "jump_left_upperarm_additional_peak_outward_deg": 18.0,
    "jump_total_peak_outward_deg": 24.0,
    "jump_peak_weight": "sin(pi*t)^1.15",
    "jump_baseline_reason": "Clear hand and cuff from scabbard during takeoff and landing",
    "rest_geometry_weights_weapon_dimensions_and_secondary_motion_preserved": True,
}
text = bpy.data.texts["KATANA_DYNAMIC_CLEARANCE.json"]
text.clear()
text.write(json.dumps(settings, indent=2))
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
path = OUT / "hand_clearance_authoring.json"
path.write_text(json.dumps(settings, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(path)}, ensure_ascii=False))
