"""Import UAL2 with its rest forward aligned to the hero; preserve the original import."""
from pathlib import Path
import json
import unreal

PROJECT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
SOURCE = PROJECT / 'SourceAssets/Animations/Quaternius/UAL2/extracted/Universal Animation Library 2[Standard]/Unity/UAL2_Standard.fbx'
DEST = '/Game/hero/CombatPreview/SourceAligned'
OUT = PROJECT / 'Saved/QA/skeleton-audit'
OUT.mkdir(parents=True, exist_ok=True)
if not SOURCE.is_file():
    raise RuntimeError('Missing licensed UAL2 FBX: ' + str(SOURCE))
if unreal.EditorAssetLibrary.does_directory_exist(DEST):
    raise RuntimeError('Refusing to overwrite aligned source directory: ' + DEST)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
options = unreal.FbxImportUI()
options.set_editor_property('import_mesh', True)
options.set_editor_property('import_as_skeletal', True)
options.set_editor_property('import_animations', True)
options.set_editor_property('import_materials', False)
options.set_editor_property('import_textures', False)
options.set_editor_property('create_physics_asset', False)
skeletal = options.get_editor_property('skeletal_mesh_import_data')
skeletal.set_editor_property('convert_scene', True)
skeletal.set_editor_property('convert_scene_unit', True)
skeletal.set_editor_property('force_front_x_axis', True)
skeletal.set_editor_property('import_rotation', unreal.Rotator(yaw=180.0))
skeletal.set_editor_property('import_uniform_scale', 1.0)
options.set_editor_property('skeletal_mesh_import_data', skeletal)
animation = options.get_editor_property('anim_sequence_import_data')
animation.set_editor_property('use_default_sample_rate', True)
animation.set_editor_property('import_meshes_in_bone_hierarchy', False)
options.set_editor_property('anim_sequence_import_data', animation)
task = unreal.AssetImportTask()
task.set_editor_property('filename', str(SOURCE))
task.set_editor_property('destination_path', DEST)
task.set_editor_property('destination_name', 'SKM_Quaternius_UAL2')
task.set_editor_property('automated', True)
task.set_editor_property('replace_existing', False)
task.set_editor_property('save', True)
task.set_editor_property('options', options)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
paths = list(task.get_editor_property('imported_object_paths'))
mesh = unreal.load_asset(DEST + '/SKM_Quaternius_UAL2')
if not isinstance(mesh, unreal.SkeletalMesh) or not paths:
    raise RuntimeError('Aligned UAL2 import failed')
report = {'source_fbx': str(SOURCE), 'mesh': mesh.get_path_name(), 'import_yaw': 180.0,
          'animations': [p for p in paths if 'Armature_' in p]}
(OUT / 'aligned_source_import.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('ALIGNED_SOURCE_IMPORT=' + json.dumps(report))
