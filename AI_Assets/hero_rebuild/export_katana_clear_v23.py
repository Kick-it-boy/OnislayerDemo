"""Export v23 rig, body, katana and all three clips without saving over Blend."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "OniHero_Rebuilt_KatanaClear_v23.blend"
OUTPUT = ROOT / "OniHero_Rebuilt_KatanaClear_v23.fbx"
OUT = ROOT.parent.parent / "Saved" / "QA" / "hero-katana-v23-ue"
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError(f"Explicitly load {SOURCE}")
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects["Hero_Rig"]
objects = [bpy.data.objects[name] for name in ("Hero_Surface", "Hero_Sword", "Hero_Scabbard")]
assert len(rig.data.bones) == 45
paths = {
    "Color_": ROOT / "textures" / "T_Hero_Rebuilt_BaseColor.jpg",
    "NormalGL_": ROOT / "textures" / "T_Hero_Rebuilt_NormalGL.png",
    "ORM_": ROOT / "textures" / "T_Hero_Rebuilt_ORM.jpg",
}
for prefix, path in paths.items():
    matches = [image for image in bpy.data.images if image.name.startswith(prefix)]
    if len(matches) != 1 or not path.is_file():
        raise RuntimeError(f"Missing texture for {prefix}")
    matches[0].filepath = str(path)
    if matches[0].packed_file:
        matches[0].unpack(method="REMOVE")
    matches[0].reload()
bpy.ops.object.select_all(action="DESELECT")
rig.select_set(True)
for obj in objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.fbx(
    filepath=str(OUTPUT), use_selection=True,
    object_types={"ARMATURE", "MESH"}, path_mode="RELATIVE",
    mesh_smooth_type="FACE", use_armature_deform_only=True,
    add_leaf_bones=False, bake_anim=True,
    bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
    bake_anim_use_all_actions=True, bake_anim_force_startend_keying=True,
    bake_anim_step=1.0, bake_anim_simplify_factor=0.0,
)
if not OUTPUT.is_file() or OUTPUT.stat().st_size < 1000:
    raise RuntimeError("FBX export failed")
report = {
    "source_blend": str(SOURCE), "fbx": str(OUTPUT), "bytes": OUTPUT.stat().st_size,
    "objects": [obj.name for obj in objects], "bone_count": len(rig.data.bones),
    "actions": [a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")],
}
path = OUT / "fbx_export_report.json"
path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_BLENDER_RESULT=" + json.dumps(report, ensure_ascii=False))
