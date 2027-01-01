"""Read the saved v23 Blender source and render original clips without changing the file."""
from pathlib import Path
from collections import Counter
import json
import bpy
from mathutils import Quaternion, Vector

ROOT = Path(r'C:\Users\ROGx\Documents\Unreal Projects\GameRepository')
SOURCE = ROOT / 'AI_Assets/hero_rebuild/OniHero_Rebuilt_KatanaClear_v23.blend'
OUT = ROOT / 'Saved/QA/skeleton-audit/blender'
OUT.mkdir(parents=True, exist_ok=True)
if Path(bpy.data.filepath).resolve() != SOURCE.resolve():
    raise RuntimeError('The v23 source blend must be explicitly loaded')
rig = bpy.data.objects.get('Hero_Rig')
if rig is None or rig.type != 'ARMATURE':
    raise RuntimeError('Hero_Rig is missing')
report = {'source': str(SOURCE), 'rig_matrix_world': [list(row) for row in rig.matrix_world], 'objects': [], 'bones': []}
for obj in bpy.data.objects:
    if obj.type != 'MESH':
        continue
    modifiers = [{'type': m.type, 'rig': m.object.name if m.type == 'ARMATURE' and m.object else None} for m in obj.modifiers]
    groups = {}
    for group in obj.vertex_groups:
        vertices = [v.index for v in obj.data.vertices if any(g.group == group.index and g.weight > 0.5 for g in v.groups)]
        if vertices:
            groups[group.name] = len(vertices)
    report['objects'].append({'name': obj.name, 'vertices': len(obj.data.vertices), 'modifiers': modifiers,
        'matrix_world': [list(row) for row in obj.matrix_world], 'dominant_groups': groups})
for bone in rig.data.bones:
    report['bones'].append({'name': bone.name, 'parent': bone.parent.name if bone.parent else None,
        'head_local': list(bone.head_local), 'tail_local': list(bone.tail_local),
        'matrix_local': [list(row) for row in bone.matrix_local]})
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.render.resolution_x = 650
scene.render.resolution_y = 800
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
world = bpy.data.worlds.new('Readonly_QA_World')
world.use_nodes = True
background = world.node_tree.nodes.get('Background')
if background is None:
    background = world.node_tree.nodes.new('ShaderNodeBackground')
background.inputs['Color'].default_value = (0.12, 0.14, 0.18, 1)
background.inputs['Strength'].default_value = 0.65
output = world.node_tree.nodes.get('World Output')
if output is None:
    output = world.node_tree.nodes.new('ShaderNodeOutputWorld')
if not output.inputs['Surface'].is_linked:
    world.node_tree.links.new(background.outputs['Background'], output.inputs['Surface'])
scene.world = world

def aim(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat('-Z', 'Y').to_euler()

for name, position, energy, size, color in [('Key', (-2.8, -3.8, 4), 700, 3, (1, .88, .77)),
        ('Fill', (3, -2, 2), 450, 2.5, (.72, .84, 1)), ('Rim', (0, 3, 3.8), 850, 2.4, (1, .94, .84))]:
    data = bpy.data.lights.new(name, 'AREA')
    data.energy, data.shape, data.size, data.color = energy, 'DISK', size, color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = position
    aim(obj, Vector((0, 0, .95)))
camera_data = bpy.data.cameras.new('Readonly_QA_Camera')
camera = bpy.data.objects.new('Readonly_QA_Camera', camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
camera_data.type = 'ORTHO'
camera_data.ortho_scale = 2.15
camera_data.clip_start = .001
camera_data.clip_end = 100
rig.animation_data_create()
report['renders'] = []
for action_name, frames in [('A_Hero_Idle_Breath', [1]), ('A_Hero_Run', [1, 7, 13])]:
    action = bpy.data.actions.get(action_name)
    if action is None:
        raise RuntimeError('Missing action: ' + action_name)
    for frame in frames:
        for bone in rig.pose.bones:
            bone.location = (0, 0, 0)
            bone.rotation_quaternion = Quaternion()
            bone.scale = (1, 1, 1)
        rig.animation_data.action = action
        try:
            rig.animation_data.action_slot = action.slots[0]
        except Exception:
            pass
        scene.frame_set(frame)
        bpy.context.view_layer.update()
        for view, position in [('front', (0, 5.5, 1.1)), ('side', (5.5, 0, 1.1))]:
            camera.location = position
            aim(camera, Vector((0, 0, .95)))
            path = OUT / ('%s_%03d_%s.png' % (action_name, frame, view))
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            report['renders'].append(str(path))
            print('QA_RENDER=' + str(path))
(OUT / 'blender_audit.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('BLENDER_AUDIT=' + str(OUT / 'blender_audit.json'))
