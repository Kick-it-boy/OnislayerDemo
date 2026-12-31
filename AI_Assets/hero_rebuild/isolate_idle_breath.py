"""Isolate idle chest scaling from the head and arms; save a new authored version."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "OniHero_Rebuilt_Animated_v02.blend"
REPORT = ROOT / "animation_isolation_report_v02.json"
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects["Hero_Rig"]
for name in ("neck_01", "clavicle_l", "clavicle_r"):
    rig.data.bones[name].inherit_scale = "NONE"
action = bpy.data.actions["A_Hero_Idle_Breath"]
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
for curve in curves:
    if curve.data_path == 'pose.bones["spine_02"].location':
        for point in curve.keyframe_points:
            point.co.y = 0.0
            point.handle_left.y = 0.0
            point.handle_right.y = 0.0
        curve.update()
rig.animation_data_create()
rig.animation_data.action = action
rig.animation_data.action_slot = action.slots[0]
scene = bpy.context.scene
scene.frame_set(31)
bpy.context.view_layer.update()
report = {
    "source": str(Path(bpy.data.filepath)),
    "output": str(OUTPUT),
    "inherit_scale_none": ["neck_01", "clavicle_l", "clavicle_r"],
    "chest_translation_removed": True,
    "reason": "Keep idle head, hair, hands and lower body visually stationary; only chest volume changes",
}
REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT))
print("KIMI_BLENDER_RESULT=" + json.dumps({"savedBlend": str(OUTPUT), "report": str(REPORT)}))
