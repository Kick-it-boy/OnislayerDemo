"""Read-only audit of the hero skeleton, skin weights, animation chains and retarget maps."""
from pathlib import Path
from collections import Counter, defaultdict
import json
import math
import unreal

ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
OUT = ROOT / 'Saved/QA/skeleton-audit'
OUT.mkdir(parents=True, exist_ok=True)
MESH_PATH = '/Game/hero/KatanaClear_v23/SK_HeroBody_KatanaClear_v23'
SOURCE_PATH = '/Game/hero/CombatPreview/Source/SKM_Quaternius_UAL2'
BONES = ['Hero_Rig', 'root', 'pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'head',
         'clavicle_l', 'upperarm_l', 'lowerarm_l', 'hand_l', 'clavicle_r', 'upperarm_r', 'lowerarm_r', 'hand_r',
         'thigh_l', 'calf_l', 'foot_l', 'ball_l', 'thigh_r', 'calf_r', 'foot_r', 'ball_r',
         'weapon_scabbard', 'weapon_sword']
SOURCE_BONES = ['pelvis', 'spine_01', 'spine_02', 'spine_03', 'neck_01', 'Head', 'clavicle_l', 'upperarm_l',
                'lowerarm_l', 'hand_l', 'clavicle_r', 'upperarm_r', 'lowerarm_r', 'hand_r',
                'thigh_l', 'calf_l', 'foot_l', 'ball_l', 'thigh_r', 'calf_r', 'foot_r', 'ball_r']


def transform(t):
    values = [t.translation.x, t.translation.y, t.translation.z,
              t.rotation.x, t.rotation.y, t.rotation.z, t.rotation.w,
              t.scale3d.x, t.scale3d.y, t.scale3d.z]
    return {'translation': values[:3], 'quaternion': values[3:7], 'scale': values[7:],
            'finite': all(math.isfinite(v) for v in values)}


def load_mesh(path):
    mesh = unreal.load_asset(path)
    if not isinstance(mesh, unreal.SkeletalMesh):
        raise RuntimeError('Missing skeletal mesh: ' + path)
    dynamic = unreal.DynamicMesh()
    dynamic, outcome = unreal.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(
        mesh, dynamic, unreal.GeometryScriptCopyMeshFromAssetOptions(), unreal.GeometryScriptMeshReadLOD())
    if outcome != unreal.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError('Could not read mesh %s: %s' % (path, outcome))
    dynamic, info = unreal.GeometryScript_BoneWeights.get_all_bones_info(dynamic)
    return mesh, dynamic, info


def audit_skeleton(mesh, dynamic, info, source_clip=None):
    skeleton = mesh.get_editor_property('skeleton')
    pose = skeleton.get_reference_pose()
    bones = []
    for b in info:
        name = str(b.get_editor_property('name'))
        local = pose.get_ref_bone_pose(name, unreal.AnimPoseSpaces.LOCAL)
        world = pose.get_ref_bone_pose(name, unreal.AnimPoseSpaces.WORLD)
        entry = {'index': b.get_editor_property('index'), 'name': name,
                 'parent_index': b.get_editor_property('parent_index'),
                 'local': transform(local), 'world': transform(world),
                 'geometry_local': transform(b.get_editor_property('local_transform'))}
        if source_clip:
            chain = [str(n) for n in unreal.AnimationLibrary.find_bone_path_to_root(source_clip, name)]
            entry['animation_parent'] = chain[1] if len(chain) > 1 else None
        bones.append(entry)
    by_index = {b['index']: b for b in bones}
    problems = []
    roots = []
    for b in bones:
        parent = b['parent_index']
        if parent < 0:
            roots.append(b['name'])
        elif parent not in by_index:
            problems.append('%s: missing parent %s' % (b['name'], parent))
        elif parent >= b['index']:
            problems.append('%s: parent is not earlier in hierarchy' % b['name'])
        else:
            b['parent'] = by_index[parent]['name']
        b.setdefault('parent', None)
        if not b['local']['finite'] or not b['world']['finite']:
            problems.append('%s: non-finite reference transform' % b['name'])
        if min(b['local']['scale']) <= 0 or max(b['local']['scale']) > 1000:
            problems.append('%s: suspicious local scale %s' % (b['name'], b['local']['scale']))
        if source_clip and b.get('animation_parent') != b['parent']:
            problems.append('%s: reference parent %s != animation parent %s' % (b['name'], b['parent'], b.get('animation_parent')))
    for b in bones:
        seen, index = set(), b['index']
        while index >= 0:
            if index in seen:
                problems.append('%s: hierarchy cycle' % b['name'])
                break
            seen.add(index)
            index = by_index[index]['parent_index']
    vertex_count = unreal.GeometryScript_MeshQueries.get_vertex_count(dynamic)
    bone_vertices = Counter()
    bone_influences = Counter()
    weight_sum_histogram = Counter()
    bad_vertices, zero_weight, excessive_influences = [], [], []
    for vertex_id in range(vertex_count):
        if not unreal.GeometryScript_MeshQueries.is_valid_vertex_id(dynamic, vertex_id):
            continue
        dynamic, weights, valid = unreal.GeometryScript_BoneWeights.get_vertex_bone_weights(dynamic, vertex_id)
        if not valid or not weights:
            zero_weight.append(vertex_id)
            continue
        total = 0.0
        largest = (-1.0, None)
        for w in weights:
            index, weight = w.get_editor_property('bone_index'), w.get_editor_property('weight')
            if index not in by_index or not math.isfinite(weight) or weight < 0:
                bad_vertices.append({'vertex': vertex_id, 'bone_index': index, 'weight': weight})
                continue
            total += weight
            bone_influences[by_index[index]['name']] += 1
            if weight > largest[0]:
                largest = (weight, by_index[index]['name'])
        if largest[1]:
            bone_vertices[largest[1]] += 1
        weight_sum_histogram[round(total, 3)] += 1
        if not 0.999 <= total <= 1.001:
            bad_vertices.append({'vertex': vertex_id, 'weight_sum': total})
        if len(weights) > 8:
            excessive_influences.append({'vertex': vertex_id, 'influences': len(weights)})
    if zero_weight:
        problems.append('%d vertices without skin weights' % len(zero_weight))
    if bad_vertices:
        problems.append('%d vertices with invalid or unnormalized weights' % len(bad_vertices))
    return {'mesh': mesh.get_path_name(), 'skeleton': skeleton.get_path_name(),
            'bone_count': len(bones), 'roots': roots, 'bones': bones, 'problems': problems,
            'skin': {'vertex_count': vertex_count, 'zero_weight_count': len(zero_weight),
                     'zero_weight_examples': zero_weight[:50], 'invalid_weight_count': len(bad_vertices),
                     'invalid_weight_examples': bad_vertices[:50], 'excessive_influence_examples': excessive_influences[:50],
                     'weight_sum_histogram': dict(weight_sum_histogram), 'dominant_vertices': dict(bone_vertices),
                     'influence_vertices': dict(bone_influences)}}


def vec(v):
    return [v.x, v.y, v.z]


def sample_animation(path):
    clip = unreal.load_asset(path)
    if not isinstance(clip, unreal.AnimSequence):
        return {'path': path, 'error': 'Not an AnimSequence'}
    is_source = '/Source/' in path
    names = SOURCE_BONES if is_source else BONES
    options = unreal.AnimPoseEvaluationOptions()
    samples = []
    duration = clip.get_play_length()
    for i in range(9):
        time = duration * i / 8.0
        pose = unreal.AnimPoseExtensions.get_anim_pose_at_time(clip, time, options)
        frame = {'time': time, 'bones': {}}
        for name in names:
            local = pose.get_bone_pose(name, unreal.AnimPoseSpaces.LOCAL)
            world = pose.get_bone_pose(name, unreal.AnimPoseSpaces.WORLD)
            frame['bones'][name] = {'local': transform(local), 'world': transform(world)}
        samples.append(frame)
    reference = clip.get_editor_property('skeleton').get_reference_pose()
    scales = {}
    for name in names:
        sample_scale = samples[0]['bones'][name]['local']['scale']
        ref_scale = reference.get_ref_bone_pose(name, unreal.AnimPoseSpaces.LOCAL).scale3d
        scales[name] = {'first_frame': sample_scale, 'reference': vec(ref_scale)}
    return {'path': path, 'skeleton': clip.get_editor_property('skeleton').get_path_name(),
            'seconds': duration, 'samples': samples, 'scales': scales}


mesh, dynamic, info = load_mesh(MESH_PATH)
source, source_dynamic, source_info = load_mesh(SOURCE_PATH)
run_path = MESH_PATH.rsplit('/', 1)[0] + '/Animations/A_Hero_Run'
run = unreal.load_asset(run_path)
report = {'hero': audit_skeleton(mesh, dynamic, info, run),
          'source': audit_skeleton(source, source_dynamic, source_info),
          'asset_chains': {}, 'animations': {}, 'retarget': {}}
animation_paths = [run_path,
                   MESH_PATH.rsplit('/', 1)[0] + '/Animations/A_Hero_Idle_Breath',
                   MESH_PATH.rsplit('/', 1)[0] + '/Animations/A_Hero_Jump',
                   '/Game/hero/CombatPreview/Source/SKM_Quaternius_UAL2Armature_A_TPose',
                   '/Game/hero/CombatPreview/Source/SKM_Quaternius_UAL2Armature_Sword_Regular_A',
                   '/Game/hero/CombatPreview/Animations/SKM_Quaternius_UAL2Armature_A_TPose',
                   '/Game/hero/CombatPreview/Animations/SKM_Quaternius_UAL2Armature_Sword_Regular_A',
                   '/Game/hero/CombatPreview/Animations/SKM_Quaternius_UAL2Armature_Sword_Regular_Combo']
for path in animation_paths:
    report['animations'][path] = sample_animation(path)
for path in ['/Game/hero/KatanaClear_v23/ABP_OniHeroTerrain', '/Game/hero/CombatPreview/ABP_OniHeroCombatPreview']:
    abp = unreal.load_asset(path)
    if isinstance(abp, unreal.AnimBlueprint):
        generated = abp.generated_class()
        report['asset_chains'][path] = {'target_skeleton': abp.get_editor_property('target_skeleton').get_path_name(),
                                        'generated_class': generated.get_path_name(),
                                        'parent_class': generated.get_class().get_path_name()}
        cdo = unreal.get_default_object(generated)
        report['asset_chains'][path]['cdo_class'] = cdo.get_class().get_path_name()
for name in ['IK_SK_HeroBody_KatanaClear_v23', 'IK_SKM_Quaternius_UAL2']:
    path = '/Game/hero/CombatPreview/Animations/' + name
    rig = unreal.load_asset(path)
    controller = unreal.IKRigController.get_controller(rig)
    preview = controller.get_skeletal_mesh() if hasattr(controller, 'get_skeletal_mesh') else None
    report['retarget'][path] = {'root': str(controller.get_retarget_root()),
        'root_motion_bone': str(controller.get_root_motion_bone()),
        'preview_mesh': preview.get_path_name() if preview else None,
        'chains': [{'name': str(c.get_editor_property('chain_name')),
                    'start': str(c.get_editor_property('start_bone').get_editor_property('bone_name')),
                    'end': str(c.get_editor_property('end_bone').get_editor_property('bone_name'))}
                   for c in controller.get_retarget_chains()]}
path = '/Game/hero/CombatPreview/Animations/RTG_SKM_Quaternius_UAL2_to_SK_HeroBody_KatanaClear_v23'
retargeter = unreal.load_asset(path)
controller = unreal.IKRetargeterController.get_controller(retargeter)
report['retarget'][path] = {'chain_map': {str(k): str(v) for k, v in controller.get_chain_map().items()},
    'ops': [{'index': i, 'name': str(controller.get_op_name(i)), 'type': controller.get_op_type_by_name(controller.get_op_name(i)),
             'enabled': controller.get_retarget_op_enabled(i)} for i in range(controller.get_num_retarget_ops())]}
for target in [unreal.RetargetSourceOrTarget.SOURCE, unreal.RetargetSourceOrTarget.TARGET]:
    key = 'source' if target == unreal.RetargetSourceOrTarget.SOURCE else 'target'
    pose_name = controller.get_current_retarget_pose_name(target)
    offsets = controller.get_retarget_pose_bone_rotation_offsets(pose_name, target)
    report['retarget'][path][key + '_pose'] = {'name': str(pose_name),
        'root_offset': vec(controller.get_retarget_pose_root_offset(pose_name, target)),
        'rotation_offsets': {str(k): [v.x, v.y, v.z, v.w] for k, v in offsets.items()}}
report['skeleton_consistent'] = all(a.get('skeleton') == report['hero']['skeleton'] for p, a in report['animations'].items() if '/Source/' not in p)
(OUT / 'asset_audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
summary = {'report': str(OUT / 'asset_audit.json'),
           'hero_bones': report['hero']['bone_count'], 'source_bones': report['source']['bone_count'],
           'hero_roots': report['hero']['roots'], 'source_roots': report['source']['roots'],
           'hero_problems': report['hero']['problems'], 'source_problems': report['source']['problems'],
           'skeleton_consistent': report['skeleton_consistent'],
           'hero_skin': {k: report['hero']['skin'][k] for k in ['vertex_count', 'zero_weight_count', 'invalid_weight_count', 'dominant_vertices']},
           'source_skin': {k: report['source']['skin'][k] for k in ['vertex_count', 'zero_weight_count', 'invalid_weight_count', 'dominant_vertices']},
           'asset_chains': report['asset_chains'], 'retarget': report['retarget']}
(OUT / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print('SKELETON_AUDIT=' + json.dumps(summary))
summary
