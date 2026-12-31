"""Import armed hero v03 as new native assets; preserve every v02 asset."""
from pathlib import Path
import json
import unreal

PROJECT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
FBX = PROJECT / "AI_Assets/hero_rebuild/OniHero_Rebuilt_Armed_v03.fbx"
OUT = PROJECT / "Saved/QA/hero-armed-v03"
OUT.mkdir(parents=True, exist_ok=True)
MESH_PATH = "/Game/hero/SK_HeroBody_Armed_v03"
BODY_MATERIAL = "/Game/hero/RebuiltMaterials/M_HeroRebuilt_ThreeBand"
CLIP_NAMES = ("A_Hero_Idle_Breath", "A_Hero_Run", "A_Hero_Jump")
ANIM_DIR = "/Game/hero/Animations/Armed_v03"
SPECS = {
    "M_Katana_Steel": ((0.34, 0.39, 0.43), 0.82, 0.28),
    "M_Katana_Edge": ((0.62, 0.67, 0.69), 0.92, 0.19),
    "M_Katana_OldGold": ((0.29, 0.17, 0.055), 0.72, 0.31),
    "M_Katana_DarkIron": ((0.027, 0.031, 0.036), 0.72, 0.34),
    "M_Katana_WineLacquer": ((0.105, 0.012, 0.024), 0.28, 0.25),
    "M_Katana_BlackWrap": ((0.014, 0.012, 0.016), 0.0, 0.83),
    "M_Katana_WineWrap": ((0.082, 0.009, 0.019), 0.0, 0.76),
    "M_Katana_Sageo": ((0.048, 0.008, 0.015), 0.0, 0.88),
}
if not FBX.is_file():
    raise RuntimeError("Missing armed FBX")
for path in (MESH_PATH, MESH_PATH + "_Skeleton") + tuple(ANIM_DIR + "/" + name for name in CLIP_NAMES):
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        raise RuntimeError("Refusing to overwrite: " + path)

asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
for name, (color, metallic, roughness) in SPECS.items():
    path = "/Game/hero/ArmedMaterials/" + name
    if not unreal.EditorAssetLibrary.does_asset_exist(path):
        material = asset_tools.create_asset(name, "/Game/hero/ArmedMaterials", unreal.Material, unreal.MaterialFactoryNew())
    else:
        material = unreal.EditorAssetLibrary.load_asset(path)
    material.set_editor_property("used_with_skeletal_mesh", True)
    color_expr = unreal.MaterialEditingLibrary.create_material_expression(material, unreal.MaterialExpressionConstant3Vector, -650, 0)
    color_expr.set_editor_property("constant", unreal.LinearColor(color[0], color[1], color[2], 1.0))
    metal_expr = unreal.MaterialEditingLibrary.create_material_expression(material, unreal.MaterialExpressionConstant, -650, 220)
    metal_expr.set_editor_property("r", metallic)
    rough_expr = unreal.MaterialEditingLibrary.create_material_expression(material, unreal.MaterialExpressionConstant, -650, 360)
    rough_expr.set_editor_property("r", roughness)
    unreal.MaterialEditingLibrary.connect_material_property(color_expr, "", unreal.MaterialProperty.MP_BASE_COLOR)
    unreal.MaterialEditingLibrary.connect_material_property(metal_expr, "", unreal.MaterialProperty.MP_METALLIC)
    unreal.MaterialEditingLibrary.connect_material_property(rough_expr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    # The commandlet has no renderer; saving the graph is sufficient and the
    # real game window compiles the material with its actual skeletal usage.
    unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)

body_material = unreal.EditorAssetLibrary.load_asset(BODY_MATERIAL)
body_material.set_editor_property("used_with_skeletal_mesh", True)
unreal.EditorAssetLibrary.save_asset(BODY_MATERIAL, only_if_is_dirty=False)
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
task.set_editor_property("destination_path", "/Game/hero")
task.set_editor_property("destination_name", "SK_HeroBody_Armed_v03")
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", False)
task.set_editor_property("save", True)
task.set_editor_property("options", options)
asset_tools.import_asset_tasks([task])
imported_paths = list(task.get_editor_property("imported_object_paths"))
unreal.log("ARMED_IMPORTED_PATHS=" + json.dumps(imported_paths))
mesh = unreal.EditorAssetLibrary.load_asset(MESH_PATH)
if not isinstance(mesh, unreal.SkeletalMesh):
    raise RuntimeError("Armed skeletal mesh import failed")
after = set(unreal.EditorAssetLibrary.list_assets("/Game/hero", recursive=True, include_folder=False))
new_paths = sorted(after - before)

slots = mesh.get_editor_property("materials")
slot_report = []
for slot in slots:
    slot_name = str(slot.get_editor_property("material_slot_name"))
    material_path = BODY_MATERIAL if slot_name.startswith("material_") else "/Game/hero/ArmedMaterials/" + slot_name
    material = unreal.EditorAssetLibrary.load_asset(material_path)
    if material is None:
        raise RuntimeError(f"No material for slot {slot_name}: {material_path}")
    slot.set_editor_property("material_interface", material)
    slot_report.append({"slot": slot_name, "material": material_path})
mesh.set_editor_property("materials", slots)
unreal.EditorAssetLibrary.save_asset(MESH_PATH, only_if_is_dirty=False)
skeleton = mesh.get_editor_property("skeleton")
if skeleton is None:
    raise RuntimeError("No armed skeleton generated")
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

socket_api = {
    "mesh_methods": [name for name in dir(mesh) if "socket" in name.lower()],
    "skeleton_methods": [name for name in dir(skeleton) if "socket" in name.lower()],
    "mesh_add_socket_doc": str(getattr(mesh, "add_socket", None).__doc__) if hasattr(mesh, "add_socket") else "",
    "skeleton_add_socket_doc": str(getattr(skeleton, "add_socket", None).__doc__) if hasattr(skeleton, "add_socket") else "",
}
bounds = mesh.get_bounds()
report = {
    "mesh": MESH_PATH,
    "skeleton": skeleton_path,
    "source_fbx": str(FBX),
    "imported_paths": imported_paths,
    "new_asset_paths": new_paths,
    "source_triangles_verified_in_blender": 45580,
    "source_vertices_verified_in_blender": 33022,
    "bounds_origin_ue_cm": [bounds.origin.x, bounds.origin.y, bounds.origin.z],
    "bounds_extent_ue_cm": [bounds.box_extent.x, bounds.box_extent.y, bounds.box_extent.z],
    "materials": slot_report,
    "animations": {name: {"path": ANIM_DIR + "/" + name, "seconds": animations[name].get_play_length()} for name in CLIP_NAMES},
    "socket_api": socket_api,
}
(OUT / "ue_import_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report, indent=2))
unreal.log("HERO_ARMED_V03_NATIVE_IMPORT_OK")
