"""Reimport the delivered FBX into an empty Blender scene for a clean check."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
FBX = ROOT / "OniHero_Rebuilt_Armed_v03.fbx"
QA = ROOT.parent.parent / "Saved" / "QA" / "hero-armed-v03"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(FBX), use_anim=True)
armatures = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
if len(armatures) != 1:
    raise RuntimeError(f"Expected one armature, got {len(armatures)}")
rig = armatures[0]
for name in ("weapon_scabbard", "weapon_sword", "hand_r", "pelvis"):
    if name not in rig.data.bones:
        raise RuntimeError("Missing FBX bone: " + name)
if rig.data.bones["weapon_scabbard"].parent.name != "pelvis" or rig.data.bones["weapon_sword"].parent.name != "weapon_scabbard":
    raise RuntimeError("FBX weapon hierarchy is incorrect")
report = {
    "fbx": str(FBX),
    "armatures": [o.name for o in armatures],
    "bone_count": len(rig.data.bones),
    "bones": [{"name": b.name, "parent": b.parent.name if b.parent else None} for b in rig.data.bones],
    "meshes": [{"name": o.name, "vertices": len(o.data.vertices), "triangles": sum(len(p.vertices)-2 for p in o.data.polygons), "materials": [m.name if m else None for m in o.data.materials], "vertex_groups": [g.name for g in o.vertex_groups]} for o in meshes],
    "actions": [{"name": a.name, "frame_range": list(a.frame_range)} for a in bpy.data.actions],
}
for partial in ("Hero_Surface", "Hero_Sword", "Hero_Scabbard"):
    if not any(partial in o.name for o in meshes):
        raise RuntimeError("Missing imported mesh: " + partial)
(QA / "fbx_reimport_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_FBX_REIMPORT_VERIFIED=" + json.dumps({"boneCount": report["bone_count"], "meshes": report["meshes"], "actions": report["actions"]}, ensure_ascii=False))
