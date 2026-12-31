"""Import the smoothing-corrected hero and reuse the verified rebuilt cel material."""
from pathlib import Path
import json
import unreal

PROJECT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
FBX = PROJECT / "AI_Assets" / "hero_rebuild" / "OniHero_Rebuilt_v01_Game_Smooth.fbx"
OUT = PROJECT / "Saved" / "QA" / "hero-rebuilt"
OUT.mkdir(parents=True, exist_ok=True)
MESH_PATH = "/Game/hero/SM_HeroBody_Rebuilt_v02"
MATERIAL_PATH = "/Game/hero/RebuiltMaterials/M_HeroRebuilt_ThreeBand"
TEXTURE_PATH = "/Game/hero/RebuiltTextures/T_Hero_Rebuilt_BaseColor"
if not FBX.is_file():
    raise RuntimeError("Missing FBX: " + str(FBX))
if unreal.EditorAssetLibrary.does_asset_exist(MESH_PATH):
    raise RuntimeError("Refusing to overwrite: " + MESH_PATH)
material = unreal.EditorAssetLibrary.load_asset(MATERIAL_PATH)
texture = unreal.EditorAssetLibrary.load_asset(TEXTURE_PATH)
if material is None or texture is None:
    raise RuntimeError("The verified rebuilt material or texture is missing")

options = unreal.FbxImportUI()
options.set_editor_property("import_mesh", True)
options.set_editor_property("import_as_skeletal", False)
options.set_editor_property("import_animations", False)
options.set_editor_property("import_materials", False)
options.set_editor_property("import_textures", False)
static_data = options.get_editor_property("static_mesh_import_data")
static_data.set_editor_property("combine_meshes", True)
static_data.set_editor_property("convert_scene", True)
static_data.set_editor_property("convert_scene_unit", True)
static_data.set_editor_property("force_front_x_axis", True)
static_data.set_editor_property("import_uniform_scale", 1.0)
static_data.set_editor_property("auto_generate_collision", False)
static_data.set_editor_property("build_nanite", False)
options.set_editor_property("static_mesh_import_data", static_data)
task = unreal.AssetImportTask()
task.set_editor_property("filename", str(FBX))
task.set_editor_property("destination_path", "/Game/hero")
task.set_editor_property("destination_name", "SM_HeroBody_Rebuilt_v02")
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", False)
task.set_editor_property("save", True)
task.set_editor_property("options", options)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
if not isinstance(mesh, unreal.StaticMesh):
    raise RuntimeError("Smooth FBX import failed")
for index in range(len(mesh.get_editor_property("static_materials"))):
    mesh.set_material(index, material)
if not unreal.EditorAssetLibrary.save_asset(MESH_PATH, only_if_is_dirty=False):
    raise RuntimeError("Failed to save smooth hero")

bounds = mesh.get_bounds()
triangles = mesh.get_num_triangles(0)
if not 7000 <= triangles <= 30000:
    raise RuntimeError(f"Unexpected triangle count: {triangles}")
report = {
    "mesh": MESH_PATH,
    "triangles_lod0": triangles,
    "vertices_lod0": mesh.get_num_vertices(0),
    "bounds_origin_ue_cm": [bounds.origin.x, bounds.origin.y, bounds.origin.z],
    "bounds_extent_ue_cm": [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z],
    "material_slots": [str(slot.material_slot_name) for slot in mesh.get_editor_property("static_materials")],
    "assigned_material": MATERIAL_PATH,
    "base_color_texture": TEXTURE_PATH,
    "source_base_color_size_pixels": [4096, 4096],
    "source_fbx": str(FBX),
    "smoothing_groups_exported": True,
    "source_front_axis_blender": "-Y",
    "force_front_x_axis": True,
    "legacy_mesh_preserved": "/Game/hero/SM_HeroBody_Cel",
}
(OUT / "import_report_v02.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_REBUILT_V02_IMPORT_OK")
