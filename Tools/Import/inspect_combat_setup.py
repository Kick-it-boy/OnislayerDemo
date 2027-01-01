"""Read-only combat integration audit; saves existing work before further edits."""
import json
import unreal

unreal.EditorLoadingAndSavingUtils.save_dirty_packages(True, True)
mesh = unreal.load_asset('/Game/hero/KatanaClear_v23/SK_HeroBody_KatanaClear_v23')
anim = unreal.load_asset('/Game/hero/KatanaClear_v23/Animations/A_Hero_Idle_Breath')
pose = mesh.get_editor_property('skeleton').get_reference_pose()
names = [str(n) for n in pose.get_bone_names()]
report = {'bone_count': len(names), 'bones': [], 'materials': []}
for index, name in enumerate(names):
    path = [str(n) for n in unreal.AnimationLibrary.find_bone_path_to_root(anim, name)]
    local = pose.get_ref_bone_pose(name, unreal.AnimPoseSpaces.LOCAL)
    world = pose.get_ref_bone_pose(name, unreal.AnimPoseSpaces.WORLD)
    report['bones'].append({
        'index': index, 'name': name, 'parent': path[1] if len(path) > 1 else None,
        'local_translation': [local.translation.x, local.translation.y, local.translation.z],
        'local_scale': [local.scale3d.x, local.scale3d.y, local.scale3d.z],
        'world_translation': [world.translation.x, world.translation.y, world.translation.z],
        'local_rotation': [local.rotation.x, local.rotation.y, local.rotation.z, local.rotation.w],
        'world_rotation': [world.rotation.x, world.rotation.y, world.rotation.z, world.rotation.w],
    })
for slot in mesh.get_editor_property('materials'):
    mat = slot.get_editor_property('material_interface')
    report['materials'].append({'slot': str(slot.get_editor_property('material_slot_name')), 'material': mat.get_path_name() if mat else None})
options = unreal.FbxImportUI()
report['fbx_options'] = [p for p in dir(options) if not p.startswith('_')]
report['anim_import_options'] = [p for p in dir(options.get_editor_property('anim_sequence_import_data')) if not p.startswith('_')]
report['montage_factory_options'] = [p for p in dir(unreal.AnimMontageFactory()) if not p.startswith('_')]
report['mesh_section_api'] = [p for p in dir(mesh) if 'section' in p or 'bone' in p or 'socket' in p]
print('COMBAT_SETUP=' + json.dumps(report))
