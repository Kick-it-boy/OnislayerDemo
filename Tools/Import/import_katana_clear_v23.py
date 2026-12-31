"""Import KatanaClear v23 as new native UE assets; preserve all v03 assets."""
from pathlib import Path
import json
import unreal

PROJECT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
FBX = PROJECT / "AI_Assets/hero_rebuild/OniHero_Rebuilt_KatanaClear_v23.fbx"
OUT = PROJECT / "Saved/QA/hero-katana-v23-ue"
OUT.mkdir(parents=True, exist_ok=True)
ASSET_DIR = "/Game/hero/KatanaClear_v23"
MESH_PATH = ASSET_DIR + "/SK_HeroBody_KatanaClear_v23"
ANIM_DIR = ASSET_DIR + "/Animations"
BODY_MATERIAL = "/Game/hero/RebuiltMaterials/M_HeroRebuilt_ThreeBand_SkinFixed_v10"
CLIP_NAMES = ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump")
if not FBX.is_file():
    raise RuntimeError(f"Missing FBX: {FBX}")
for path in (MESH_PATH, MESH_PATH + "_Skeleton") + tuple(ANIM_DIR + "/" + name for name in CLIP_NAMES):
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        raise RuntimeError("Refusing to overwrite: " + path)

# Recovery point before creating the new asset set.
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
before = set(unreal.EditorAssetLibrary.list_assets("/Game/hero", recursive=True, include_folder=False))
options = unreal.FbxImportUI()
options.set_editor_property("import_mesh", True)
options.set_editor_property("import_as_skeletal", True)
options.set_editor_property("import_animations", True)
options.set_editor_property("import_materials", False)
options.set_editor_property("import_textures", False)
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
task.set_editor_property("destination_path", ASSET_DIR)
task.set_editor_property("destination_name", "SK_HeroBody_KatanaClear_v23")
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", False)
task.set_editor_property("save", True)
task.set_editor_property("options", options)
asset_tools.import_asset_tasks([task])
imported_paths = list(task.get_editor_property("imported_object_paths"))
unreal.log("KATANA_CLEAR_IMPORTED_PATHS=" + json.dumps(imported_paths))
mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
if not isinstance(mesh, unreal.SkeletalMesh):
    raise RuntimeError("v23 skeletal mesh import failed")
after = set(unreal.EditorAssetLibrary.list_assets("/Game/hero", recursive=True, include_folder=False))
new_paths = sorted(after - before)

slots = mesh.get_editor_property("materials")
slot_report = []
for index, slot in enumerate(slots):
    slot_name = str(slot.get_editor_property("material_slot_name"))
    material_path = BODY_MATERIAL if slot_name.startswith("material_") else "/Game/hero/ArmedMaterials/" + slot_name
    material = unreal.EditorAssetLibrary.load_asset(material_path)
    if material is None:
        raise RuntimeError(f"No material for slot {slot_name}: {material_path}")
    material.set_editor_property("used_with_skeletal_mesh", True)
    slot.set_editor_property("material_interface", material)
    slots[index] = slot
    slot_report.append({"index": index, "slot": slot_name, "material": material_path})
mesh.set_editor_property("materials", slots)
unreal.EditorAssetLibrary.save_asset(MESH_PATH, only_if_is_dirty=False)
skeleton = mesh.get_editor_property("skeleton")
if skeleton is None:
    raise RuntimeError("No skeleton generated")
skeleton_path = skeleton.get_path_name().split(".")[0]
unreal.EditorAssetLibrary.save_asset(skeleton_path, only_if_is_dirty=False)

animations = {}
for package_path in new_paths:
    asset = unreal.EditorAssetLibrary.load_asset(package_path)
    if not isinstance(asset, unreal.AnimSequence):
        continue
    for name in CLIP_NAMES:
        if name in package_path:
            target = ANIM_DIR + "/" + name
            if package_path != target:
                if unreal.EditorAssetLibrary.does_asset_exist(target):
                    raise RuntimeError("Animation target exists: " + target)
                if not unreal.EditorAssetLibrary.rename_asset(package_path, target):
                    raise RuntimeError("Could not rename animation: " + package_path)
            animations[name] = unreal.EditorAssetLibrary.load_asset(target)
for name in CLIP_NAMES:
    if name not in animations or animations[name] is None:
        raise RuntimeError("Missing imported animation: " + name)
    unreal.EditorAssetLibrary.save_asset(ANIM_DIR + "/" + name, only_if_is_dirty=False)

bounds = mesh.get_bounds()
for material_path in {BODY_MATERIAL} | {item["material"] for item in slot_report}:
    unreal.EditorAssetLibrary.save_asset(material_path, only_if_is_dirty=False)
report = {
    "mesh": MESH_PATH, "skeleton": skeleton_path, "source_fbx": str(FBX),
    "source_bone_count_verified_in_blender": 45,
    "source_mesh_objects_verified_in_blender": ["Hero_Surface", "Hero_Sword", "Hero_Scabbard"],
    "imported_paths": imported_paths, "new_asset_paths": new_paths,
    "bounds_origin_ue_cm": [bounds.origin.x, bounds.origin.y, bounds.origin.z],
    "bounds_extent_ue_cm": [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z],
    "materials": slot_report,
    "animations": {name: {"path": ANIM_DIR + "/" + name, "seconds": animations[name].get_play_length()} for name in CLIP_NAMES},
}
path = OUT / "ue_import_report.json"
path.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_KATANA_CLEAR_V23_NATIVE_IMPORT_OK")
