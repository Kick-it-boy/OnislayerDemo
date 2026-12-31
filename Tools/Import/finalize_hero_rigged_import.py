"""Validate and record the already imported native hero assets without reimporting them."""
from pathlib import Path
import json
import unreal

OUT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\hero-rigged")
OUT.mkdir(parents=True, exist_ok=True)
MESH_PATH = "/Game/hero/SK_HeroBody_Rebuilt"
CLIP_NAMES = ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump")
mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
if not isinstance(mesh, unreal.SkeletalMesh):
    raise RuntimeError("Missing skeletal hero")
skeleton = mesh.get_editor_property("skeleton")
if skeleton is None:
    raise RuntimeError("Missing hero skeleton")
animations = {}
for name in CLIP_NAMES:
    path = "/Game/hero/Animations/" + name
    asset = unreal.EditorAssetLibrary.load_asset(path)
    if not isinstance(asset, unreal.AnimSequence):
        raise RuntimeError("Missing animation " + path)
    animations[name] = {"path": path, "seconds": asset.get_play_length()}
material = unreal.EditorAssetLibrary.load_asset("/Game/hero/RebuiltMaterials/M_HeroRebuilt_ThreeBand")
unreal.log("SKELETAL_MATERIAL_METHODS=" + str([name for name in dir(mesh) if "material" in name.lower()]))
slots = mesh.get_editor_property("materials")
for index in range(len(slots)):
    if hasattr(mesh, "set_material"):
        mesh.set_material(index, material)
    else:
        slot = slots[index]
        slot.material_interface = material
        slots[index] = slot
if not hasattr(mesh, "set_material"):
    mesh.set_editor_property("materials", slots)
unreal.EditorAssetLibrary.save_asset(MESH_PATH, only_if_is_dirty=False)
materials = [slot.get_editor_property("material_interface").get_path_name().split(".")[0] for slot in mesh.get_editor_property("materials")]
if not materials or any(path != "/Game/hero/RebuiltMaterials/M_HeroRebuilt_ThreeBand" for path in materials):
    raise RuntimeError("Unexpected skeletal material assignment: " + str(materials))
bounds = mesh.get_bounds()
report = {
    "mesh": MESH_PATH,
    "skeleton": skeleton.get_path_name().split(".")[0],
    "materials": materials,
    "source_triangles_verified_in_blender": 29382,
    "source_vertices_verified_in_blender": 18834,
    "bounds_origin_ue_cm": [bounds.origin.x, bounds.origin.y, bounds.origin.z],
    "bounds_extent_ue_cm": [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z],
    "animations": animations,
}
(OUT / "import_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_RIGGED_NATIVE_ASSETS_OK")
