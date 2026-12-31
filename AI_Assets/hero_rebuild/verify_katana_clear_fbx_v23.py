"""Reimport v23 FBX into an empty scene and verify meshes, rig and clips."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
FBX = ROOT / "OniHero_Rebuilt_KatanaClear_v23.fbx"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v23-ue"
OUT.mkdir(parents=True, exist_ok=True)
if not FBX.is_file():
    raise RuntimeError(f"Missing {FBX}")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FBX), use_anim=True)
armatures = [obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"]
meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
if len(armatures) != 1:
    raise RuntimeError(f"Expected one armature, got {len(armatures)}")
rig = armatures[0]
assert len(rig.data.bones) == 45, len(rig.data.bones)
for name in ("weapon_scabbard", "weapon_sword", "hand_l", "pelvis", "coat_l_03", "hair_back_l_03"):
    assert name in rig.data.bones, name
assert rig.data.bones["weapon_scabbard"].parent.name == "pelvis"
assert rig.data.bones["weapon_sword"].parent.name == "weapon_scabbard"
for partial in ("Hero_Surface", "Hero_Sword", "Hero_Scabbard"):
    assert any(partial in obj.name for obj in meshes), partial
report = {
    "fbx": str(FBX), "bone_count": len(rig.data.bones),
    "bones": [{"name": bone.name, "parent": bone.parent.name if bone.parent else None} for bone in rig.data.bones],
    "meshes": [{"name": obj.name, "vertices": len(obj.data.vertices), "materials": [m.name if m else None for m in obj.data.materials]} for obj in meshes],
    "actions": [{"name": action.name, "frame_range": list(action.frame_range)} for action in bpy.data.actions],
}
for partial in ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump"):
    assert any(partial in action.name for action in bpy.data.actions), partial
path = OUT / "fbx_reimport_report.json"
path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_FBX_REIMPORT_VERIFIED=" + json.dumps({"boneCount": report["bone_count"], "meshCount": len(meshes), "actions": report["actions"]}, ensure_ascii=False))
