"""Export the authored humanoid rig and all three clips without overwriting the Blend."""
from pathlib import Path
import json
import bpy

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "OniHero_Rebuilt_Rigged_Animated_v02.fbx"
if OUTPUT.exists():
    raise RuntimeError(f"Refusing to overwrite: {OUTPUT}")
rig = bpy.data.objects.get("Hero_Rig")
mesh = bpy.data.objects.get("Hero_Surface")
if not rig or not mesh:
    raise RuntimeError("Rigged hero is incomplete")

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
mesh.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.fbx(
    filepath=str(OUTPUT),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    path_mode="RELATIVE",
    mesh_smooth_type="FACE",
    use_armature_deform_only=True,
    add_leaf_bones=False,
    bake_anim=True,
    bake_anim_use_all_bones=True,
    bake_anim_use_nla_strips=False,
    bake_anim_use_all_actions=True,
    bake_anim_force_startend_keying=True,
    bake_anim_step=1.0,
    bake_anim_simplify_factor=0.0,
)
if not OUTPUT.is_file() or OUTPUT.stat().st_size < 1000:
    raise RuntimeError("Animated FBX export failed")
report = {"source_blend": str(Path(bpy.data.filepath)), "fbx": str(OUTPUT), "bytes": OUTPUT.stat().st_size, "actions": [a.name for a in bpy.data.actions if a.name.startswith("A_Hero_")]}
(ROOT / "animated_fbx_export_report_v02.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print("KIMI_BLENDER_RESULT=" + json.dumps(report))
