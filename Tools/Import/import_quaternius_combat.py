"""Import the licensed Quaternius UAL2 FBX without touching the hero's existing assets."""
from pathlib import Path
import json
import unreal

PROJECT = Path(r"C:\Users\ROGx\Documents\Unreal Projects\GameRepository")
SOURCE = PROJECT / "SourceAssets/Animations/Quaternius/UAL2/extracted/Universal Animation Library 2[Standard]/Unity/UAL2_Standard.fbx"
DEST = "/Game/hero/CombatPreview/Source"
OUT = PROJECT / "Saved/QA/combat-preview"
OUT.mkdir(parents=True, exist_ok=True)
if not SOURCE.is_file():
    raise RuntimeError(f"Missing licensed source: {SOURCE}")
if unreal.EditorAssetLibrary.does_directory_exist(DEST):
    raise RuntimeError(f"Refusing to overwrite existing import directory: {DEST}")
if not unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True):
    raise RuntimeError("Could not save the recovery point")

options = unreal.FbxImportUI()
options.set_editor_property("import_mesh", True)
options.set_editor_property("import_as_skeletal", True)
options.set_editor_property("import_animations", True)
options.set_editor_property("import_materials", False)
options.set_editor_property("import_textures", False)
options.set_editor_property("create_physics_asset", False)
skeletal = options.get_editor_property("skeletal_mesh_import_data")
skeletal.set_editor_property("convert_scene", True)
skeletal.set_editor_property("convert_scene_unit", True)
skeletal.set_editor_property("force_front_x_axis", True)
skeletal.set_editor_property("import_uniform_scale", 1.0)
options.set_editor_property("skeletal_mesh_import_data", skeletal)
anim_data = options.get_editor_property("anim_sequence_import_data")
anim_data.set_editor_property("use_default_sample_rate", True)
anim_data.set_editor_property("import_meshes_in_bone_hierarchy", False)
options.set_editor_property("anim_sequence_import_data", anim_data)
task = unreal.AssetImportTask()
task.set_editor_property("filename", str(SOURCE))
task.set_editor_property("destination_path", DEST)
task.set_editor_property("destination_name", "SKM_Quaternius_UAL2")
task.set_editor_property("automated", True)
task.set_editor_property("replace_existing", False)
task.set_editor_property("save", True)
task.set_editor_property("options", options)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
paths = list(task.get_editor_property("imported_object_paths"))
if not paths:
    raise RuntimeError("UAL2 import returned no assets")

mesh = unreal.load_asset(DEST + "/SKM_Quaternius_UAL2")
if not isinstance(mesh, unreal.SkeletalMesh):
    raise RuntimeError("UAL2 skeletal mesh was not created")
report = {"source_fbx": str(SOURCE), "source_mesh": mesh.get_path_name(), "imported_paths": paths, "animations": []}
for path in paths:
    asset = unreal.load_asset(path)
    if isinstance(asset, unreal.AnimSequence):
        report["animations"].append({"name": asset.get_name(), "path": asset.get_path_name().split(".")[0], "seconds": asset.get_play_length()})
(OUT / "source_import_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
report
