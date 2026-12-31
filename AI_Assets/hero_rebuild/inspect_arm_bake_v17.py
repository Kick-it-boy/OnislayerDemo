"""Read-only inspection of upper-arm animation in an explicitly loaded blend."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
source = Path(bpy.data.filepath).resolve()
if source.stem not in {"OniHero_Rebuilt_KatanaClear_v16", "OniHero_Rebuilt_KatanaClear_v17"}:
    raise RuntimeError("Load v16 or v17 explicitly")
rig = bpy.data.objects["Hero_Rig"]
report = {"source": str(source), "samples": [], "actions": {}}
for name, end in (("A_Hero_Idle_Breath", 121), ("A_Hero_Run", 25), ("A_Hero_Jump", 36)):
    action = bpy.data.actions[name]
    rig.animation_data.action = action
    rig.animation_data.action_slot = action.slots[0]
    frames = (1, 16) if name == "A_Hero_Jump" else (1, 7, 13, 19) if name == "A_Hero_Run" else (1,)
    curves = []
    for layer in action.layers:
        for strip in layer.strips:
            bag = strip.channelbag(action.slots[0])
            if bag:
                curves.extend(bag.fcurves)
    report["actions"][name] = [
        {"path": c.data_path, "index": c.array_index, "keys": [list(k.co) for k in c.keyframe_points]}
        for c in curves if c.data_path == 'pose.bones["upperarm_l"].rotation_quaternion'
    ]
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        pose = rig.pose.bones["upperarm_l"]
        hand = rig.pose.bones["hand_l"]
        report["samples"].append({
            "action": name,
            "frame": frame,
            "mode": pose.rotation_mode,
            "quaternion": list(pose.rotation_quaternion),
            "euler": list(pose.rotation_euler),
            "upperarm_matrix": [list(row) for row in pose.matrix],
            "hand_head": list(hand.head),
        })
path = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v17" / f"{source.stem}_arm_inspection.json"
path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_INSPECTION=" + str(path))
