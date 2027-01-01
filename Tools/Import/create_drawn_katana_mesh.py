"""Extract the existing sword geometry into a guard-centred static mesh; do not alter its shape."""
from pathlib import Path
import json
import unreal

MESH_PATH = '/Game/hero/KatanaClear_v23/SK_HeroBody_KatanaClear_v23'
OUT_PATH = '/Game/hero/CombatPreview/SM_HeroKatana_Drawn'
REPORT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository\Saved\QA\combat-preview\drawn_katana_report.json')
existing_mesh = unreal.load_asset(OUT_PATH) if unreal.EditorAssetLibrary.does_asset_exist(OUT_PATH) else None
if existing_mesh is not None and not isinstance(existing_mesh, unreal.StaticMesh):
    raise RuntimeError('Unexpected asset type at ' + OUT_PATH)
unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
mesh = unreal.load_asset(MESH_PATH)
dynamic = unreal.DynamicMesh()
read_options = unreal.GeometryScriptCopyMeshFromAssetOptions()
read_options.set_editor_property('request_tangents', True)
read_options.set_editor_property('apply_build_settings', True)
read_lod = unreal.GeometryScriptMeshReadLOD()
read_lod.set_editor_property('lod_index', 0)
dynamic, outcome = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh, dynamic, read_options, read_lod)
material_list, material_indices, material_names, material_outcome = unreal.GeometryScript_AssetUtils.get_lod_material_list_from_skeletal_mesh(mesh, read_lod)
dynamic, valid, sword_bone_index = unreal.GeometryScript_BoneWeights.get_bone_index(dynamic, 'weapon_sword')
if not valid:
    raise RuntimeError('The source sword bone weights are missing')
vertex_count = unreal.GeometryScript_MeshQueries.get_vertex_count(dynamic)
remove_triangles = set()
kept_vertices = 0
for vertex_id in range(vertex_count):
    if not unreal.GeometryScript_MeshQueries.is_valid_vertex_id(dynamic, vertex_id):
        continue
    dynamic, weight, valid_weight = unreal.GeometryScript_BoneWeights.get_largest_vertex_bone_weight(dynamic, vertex_id)
    if valid_weight and weight.get_editor_property('bone_index') == sword_bone_index and weight.get_editor_property('weight') > 0.5:
        kept_vertices += 1
    else:
        dynamic, triangles = unreal.GeometryScript_MeshQueries.get_vertex_connected_triangles(dynamic, vertex_id)
        remove_triangles.update(int(t) for t in triangles)
dynamic, selection = unreal.GeometryScript_MeshSelection.convert_index_array_to_mesh_selection(dynamic, sorted(remove_triangles), unreal.GeometryScriptMeshSelectionType.TRIANGLES)
dynamic, deleted = unreal.GeometryScript_MeshEdits.delete_selected_triangles_from_mesh(dynamic, selection)
dynamic = unreal.GeometryScript_MeshRepair.compact_mesh(dynamic)
remaining = unreal.GeometryScript_MeshQueries.get_vertex_count(dynamic)
if kept_vertices < 100 or remaining < 100:
    raise RuntimeError(f'Sword extraction failed: kept={kept_vertices}, remaining={remaining}')

raw_bounds = unreal.GeometryScript_MeshQueries.get_mesh_bounding_box(dynamic)
pose = mesh.get_editor_property('skeleton').get_reference_pose()
weapon_frame = pose.get_ref_bone_pose('weapon_sword', unreal.AnimPoseSpaces.WORLD)
weapon_reference_scale = [weapon_frame.scale3d.x, weapon_frame.scale3d.y, weapon_frame.scale3d.z]
# Geometry Script supplies component-space centimetres; strip the skeleton's
# import-unit compensation from the reference frame before centring the guard.
weapon_frame.scale3d = unreal.Vector(1.0, 1.0, 1.0)
dynamic = unreal.GeometryScript_MeshTransforms.inverse_transform_mesh(dynamic, weapon_frame)
# In the imported bone frame the blade extends along local -Y and the handle
# along +Y. Centre the mesh on a natural grip 14 cm behind the guard.
dynamic = unreal.GeometryScript_MeshTransforms.translate_mesh(dynamic, unreal.Vector(0.0, -14.0, 0.0))
local_bounds = unreal.GeometryScript_MeshQueries.get_mesh_bounding_box(dynamic)
create_options = unreal.GeometryScriptCreateNewStaticMeshAssetOptions()
create_options.set_editor_property('enable_nanite', False)
create_options.set_editor_property('enable_recompute_normals', False)
create_options.set_editor_property('enable_recompute_tangents', False)
if existing_mesh is not None:
    static_mesh = existing_mesh
    write_options = unreal.GeometryScriptCopyMeshToAssetOptions()
    write_options.set_editor_property('replace_materials', True)
    dynamic, write_outcome = unreal.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(dynamic, static_mesh, write_options, unreal.GeometryScriptMeshWriteLOD())
else:
    static_mesh, create_outcome = unreal.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dynamic, OUT_PATH, create_options)
if not isinstance(static_mesh, unreal.StaticMesh):
    raise RuntimeError('Static sword mesh creation failed')
static_slots = static_mesh.get_editor_property('static_materials')
for index, material in enumerate(material_list):
    if index >= len(static_slots):
        break
    entry = static_slots[index]
    entry.set_editor_property('material_interface', material)
    entry.set_editor_property('material_slot_name', material_names[index])
    static_slots[index] = entry
static_mesh.set_editor_property('static_materials', static_slots)
unreal.EditorAssetLibrary.save_asset(OUT_PATH, only_if_is_dirty=False)
asset_bounds = static_mesh.get_bounds()
report = {
    'source_mesh': MESH_PATH, 'static_mesh': OUT_PATH,
    'kept_sword_vertices': kept_vertices, 'removed_non_sword_triangles': deleted,
    'remaining_vertices': remaining, 'bone_index': sword_bone_index,
    'weapon_reference_scale_removed': weapon_reference_scale,
    'grip_offset_cm_along_local_y': -14.0,
    'blade_axis': 'local -Y',
    'raw_source_bounds_min_cm': [raw_bounds.min.x, raw_bounds.min.y, raw_bounds.min.z],
    'raw_source_bounds_max_cm': [raw_bounds.max.x, raw_bounds.max.y, raw_bounds.max.z],
    'local_bounds_min_cm': [local_bounds.min.x, local_bounds.min.y, local_bounds.min.z],
    'local_bounds_max_cm': [local_bounds.max.x, local_bounds.max.y, local_bounds.max.z],
    'static_asset_bounds_origin_cm': [asset_bounds.origin.x, asset_bounds.origin.y, asset_bounds.origin.z],
    'static_asset_bounds_extent_cm': [asset_bounds.box_extent.x, asset_bounds.box_extent.y, asset_bounds.box_extent.z],
    'material_slots': [str(n) for n in material_names],
}
REPORT.write_text(json.dumps(report, indent=2), encoding='utf-8')
report
