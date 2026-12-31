"""Import the rigged hero, its three clips, and enable the verified cel material for skinning."""
from pathlib import Path
import json
import unreal

PROJECT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
FBX = PROJECT / "AI_Assets/hero_rebuild/OniHero_Rebuilt_Rigged_Animated_v02.fbx"
OUT = PROJECT / "Saved/QA/hero-rigged"
OUT.mkdir(parents=True, exist_ok=True)
MESH_PATH = "/Game/hero/SK_HeroBody_Rebuilt"
MATERIAL_PATH = "/Game/hero/RebuiltMaterials/M_HeroRebuilt_ThreeBand"
CLIP_NAMES = ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump")
if not FBX.is_file():
    raise RuntimeError("Missing animated FBX")
for path in (MESH_PATH, MESH_PATH + "_Skeleton") + tuple("/Game/hero/Animations/" + name for name in CLIP_NAMES):
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        raise RuntimeError("Refusing to overwrite: " + path)

material = unreal.EditorAssetLibrary.load_asset(MATERIAL_PATH)
if material is None:
    raise RuntimeError("Verified rebuilt material is missing")
material.set_editor_property("used_with_skeletal_mesh", True)
unreal.EditorAssetLibrary.save_asset(MATERIAL_PATH, only_if_is_dirty=False)

options = unreal.FbxImportUI()
options.set_editor_property("import_mesh", True)
options.set_editor_property("import_as_skeletal", True)
options.set_editor_property("import_animations", True)
options.set_editor_property("import_materials", False)
options.set_editor_property("import_textures", False)
# With no skeleton assigned, the FBX importer creates one automatically.
skeletal_data = options.get_editor_property("skeletal_mesh_import_data")
skeletal_data.set_editor_property("convert_scene", True)
skeletal_data.set_editor_property("convert_scene_unit", True)
skeletal_data.set_editor_property("force_front_x_axis", True)
skeletal_data.set_editor_property("import_uniform_scale", 1.0)
options.set_editor_property("skeletal_mesh_import_data", skeletal_data)
animation_data = options.get_editor_property("anim_sequence_import_data")
animation_data.set_editor_property("use_default_sample_rate", True)
animation_data.set_editor_property("import_meshes_in_bone_hierarchy", False)
options.set_editor_property("anim_sequence_import_data", animation_data)

task = unreal.AssetImportTask()
task.set_editor_property("filename", str(FBX))
task.set_editor_property("destination_path", "/Game/hero")
task.set_editor_property("destination_name", "SK_HeroBody_Rebuilt")
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", False)
task.set_editor_property("save", True)
task.set_editor_property("options", options)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
imported_paths = list(task.get_editor_property("imported_object_paths"))
unreal.log("HERO_RIG_IMPORTED_PATHS=" + json.dumps(imported_paths))
mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
if not isinstance(mesh, unreal.SkeletalMesh):
    raise RuntimeError("Skeletal hero import failed: " + MESH_PATH)

slots = mesh.get_editor_property("materials")
for slot in slots:
    slot.set_editor_property("material_interface", material)
mesh.set_editor_property("materials", slots)
unreal.EditorAssetLibrary.save_asset(MESH_PATH, only_if_is_dirty=False)
skeleton = mesh.get_editor_property("skeleton")
if skeleton is None:
    raise RuntimeError("No skeleton was generated")
unreal.EditorAssetLibrary.save_asset(skeleton.get_path_name().split(".")[0], only_if_is_dirty=False)

# Multi-take FBX imports may include the Blender armature namespace. Normalize
# the resulting native assets to the exact paths used by the character class.
animation_assets = {}
for package_path in unreal.EditorAssetLibrary.list_assets("/Game/hero", recursive=True, include_folder=False):
    asset = unreal.EditorAssetLibrary.load_asset(package_path)
    if not isinstance(asset, unreal.AnimSequence):
        continue
    for name in CLIP_NAMES:
        if name in package_path:
            target = "/Game/hero/Animations/" + name
            if package_path != target:
                if unreal.EditorAssetLibrary.does_asset_exist(target):
                    raise RuntimeError("Animation target already exists: " + target)
                if not unreal.EditorAssetLibrary.rename_asset(package_path, target):
                    raise RuntimeError("Could not rename animation: " + package_path)
            animation_assets[name] = unreal.EditorAssetLibrary.load_asset(target)
for name in CLIP_NAMES:
    if name not in animation_assets or animation_assets[name] is None:
        raise RuntimeError("Missing imported animation: " + name)
    path = "/Game/hero/Animations/" + name
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)

bounds = mesh.get_bounds()
report = {
    "mesh": MESH_PATH,
    "skeleton": skeleton.get_path_name().split(".")[0],
    "source_fbx": str(FBX),
    "imported_paths": imported_paths,
    "triangles_lod0": mesh.get_num_triangles(0),
    "vertices_lod0": mesh.get_num_vertices(0),
    "bounds_origin_ue_cm": [bounds.origin.x, bounds.origin.y, bounds.origin.z],
    "bounds_extent_ue_cm": [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z],
    "material": MATERIAL_PATH,
    "animations": {name: {"path": animation_assets[name].get_path_name().split(".")[0], "seconds": animation_assets[name].get_play_length()} for name in CLIP_NAMES},
}
(OUT / "import_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_RIGGED_IMPORT_OK")
