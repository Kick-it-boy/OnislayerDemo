"""Author idle breathing, an in-place run cycle, and a jump pose clip."""
from pathlib import Path
import json
import math

import bpy
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "OniHero_Rebuilt_Animated_v01.blend"
REPORT = ROOT / "animation_authoring_report.json"
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects.get("Hero_Rig")
mesh = bpy.data.objects.get("Hero_Surface")
if rig is None or mesh is None:
    raise RuntimeError("The rigged hero is incomplete")
rig.animation_data_create()
scene = bpy.context.scene
scene.render.fps = 30
scene.frame_start = 1
scene.frame_end = 121


def reset_pose():
    for pose_bone in rig.pose.bones:
        pose_bone.location = (0, 0, 0)
        pose_bone.rotation_quaternion = Quaternion()
        pose_bone.scale = (1, 1, 1)


def begin_action(name):
    reset_pose()
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    rig.animation_data.action = action
    return action


def rotate(name, axis, degrees):
    pose_bone = rig.pose.bones[name]
    local_axis = pose_bone.bone.matrix_local.to_3x3().inverted() @ Vector(axis)
    if local_axis.length < 1e-8:
        raise RuntimeError("Invalid rotation axis for " + name)
    pose_bone.rotation_quaternion = Quaternion(local_axis.normalized(), math.radians(degrees))


def key_pose(frame, rotations=True, pelvis=True):
    for pose_bone in rig.pose.bones:
        if rotations:
            pose_bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=pose_bone.name)
    if pelvis:
        rig.pose.bones["pelvis"].keyframe_insert(data_path="location", frame=frame, group="pelvis")


# 1) Idle: only the chest is keyed. The rest of the body stays perfectly still.
idle = begin_action("A_Hero_Idle_Breath")
chest = rig.pose.bones["spine_02"]
for frame, amount in ((1, 0.0), (31, 1.0), (61, 0.0), (91, 1.0), (121, 0.0)):
    chest.scale = (1.0 + 0.012 * amount, 1.0 + 0.016 * amount, 1.0 + 0.010 * amount)
    chest.location = (0.0, 0.003 * amount, 0.0)
    chest.keyframe_insert(data_path="scale", frame=frame, group="spine_02")
    chest.keyframe_insert(data_path="location", frame=frame, group="spine_02")

# 2) Run: one 24-frame cycle, in place. Opposed arm/leg swings and modest bob.
run = begin_action("A_Hero_Run")
for frame in range(1, 26, 3):
    phase = 2.0 * math.pi * (frame - 1) / 24.0
    swing = math.cos(phase)
    reset_pose()
    rotate("thigh_l", (1, 0, 0), -30.0 * swing)
    rotate("thigh_r", (1, 0, 0), 30.0 * swing)
    calf_l = 8.0 + 32.0 * max(0.0, math.sin(phase))
    calf_r = 8.0 + 32.0 * max(0.0, -math.sin(phase))
    rotate("calf_l", (1, 0, 0), calf_l)
    rotate("calf_r", (1, 0, 0), calf_r)
    rotate("foot_l", (1, 0, 0), 0.30 * swing - 0.25 * calf_l)
    rotate("foot_r", (1, 0, 0), -0.30 * swing - 0.25 * calf_r)
    rotate("upperarm_l", (1, 0, 0), 24.0 * swing)
    rotate("upperarm_r", (1, 0, 0), -24.0 * swing)
    rotate("lowerarm_l", (1, 0, 0), -18.0 - 8.0 * max(0.0, swing))
    rotate("lowerarm_r", (1, 0, 0), -18.0 - 8.0 * max(0.0, -swing))
    rotate("spine_02", (0, 0, 1), 3.0 * math.sin(phase))
    rig.pose.bones["pelvis"].location = (0.0, -0.012 * math.cos(2.0 * phase), 0.0)
    key_pose(frame)

# 3) Jump: capsule supplies vertical movement. This clip supplies extension,
# airborne knee tuck, and a landing-ready pose without root motion.
jump = begin_action("A_Hero_Jump")
jump_poses = {
    1: {"thigh": -5, "calf": 5, "arm": 20, "elbow": -15},
    7: {"thigh": -16, "calf": 24, "arm": 5, "elbow": -28},
    16: {"thigh": -32, "calf": 52, "arm": -22, "elbow": -38},
    24: {"thigh": -24, "calf": 40, "arm": -12, "elbow": -30},
    36: {"thigh": -12, "calf": 18, "arm": 12, "elbow": -18},
}
for frame, pose in jump_poses.items():
    reset_pose()
    for suffix in ("_l", "_r"):
        rotate("thigh" + suffix, (1, 0, 0), pose["thigh"])
        rotate("calf" + suffix, (1, 0, 0), pose["calf"])
        rotate("foot" + suffix, (1, 0, 0), -0.35 * pose["calf"])
        rotate("upperarm" + suffix, (1, 0, 0), pose["arm"])
        rotate("lowerarm" + suffix, (1, 0, 0), pose["elbow"])
    key_pose(frame)

reset_pose()
rig.animation_data.action = idle
scene.frame_set(1)
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
bpy.context.view_layer.objects.active = rig

report = {
    "source_blend": str(Path(bpy.data.filepath)),
    "output_blend": str(OUTPUT),
    "fps": 30,
    "actions": [
        {"name": "A_Hero_Idle_Breath", "range": [1, 121], "loop_in_game": True, "animated_bones": ["spine_02"], "chest_scale_max": [1.012, 1.016, 1.010]},
        {"name": "A_Hero_Run", "range": [1, 25], "loop_in_game": True, "root_motion": False},
        {"name": "A_Hero_Jump", "range": [1, 36], "loop_in_game": False, "root_motion": False},
    ],
    "input_contract": "CharacterMovement supplies WASD planar velocity and Space jump velocity",
}
REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "actions": [item["name"] for item in report["actions"]]}, ensure_ascii=False))
