import bpy
import json
import math
P = json.loads('{"extension":".fbx","objects":["OniHero_Root","node_4444cb2c-cd26-460c-ab9b-a29ab3c7abd5"],"overwrite":false,"path":"C:\\\\Users\\\\ROGx\\\\Documents\\\\Unreal Projects\\\\GameRepository\\\\AI_Assets\\\\hero_rebuild\\\\OniHero_Rebuilt_v01.fbx"}')

from pathlib import Path

output = Path(P['path'])
if P['extension'] == '.gltf' and any(output.parent.iterdir()):
    raise RuntimeError('Separate .gltf export requires a dedicated empty directory for its sidecars')
if output.is_symlink() or (output.exists() and not output.is_file()):
    raise RuntimeError(f"Export target is not a regular file: {output}")
if output.exists() and not P['overwrite']:
    raise RuntimeError(f"Export target already exists; refusing overwrite: {output}")
objects = []
for name in P['objects']:
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise RuntimeError(f"Object not found: {name}")
    objects.append(obj)
old_active = bpy.context.view_layer.objects.active
old_selection = [obj for obj in bpy.context.selected_objects]
try:
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    ext = P['extension']
    if ext in {'.glb', '.gltf'}:
        # glTF's apply switch is global. Applying modifiers can discard morph
        # targets; disabling it can silently discard another object's bevel.
        # The exporter also expands selected collection instances. Inspect their
        # contents for this global switch without changing the export selection.
        inspected = {}
        pending = list(objects)
        while pending:
            obj = pending.pop()
            identity = obj.as_pointer()
            if identity in inspected:
                continue
            inspected[identity] = obj
            if obj.instance_type == 'COLLECTION' and obj.instance_collection:
                pending.extend(obj.instance_collection.all_objects)
        morph_objects = [obj for obj in inspected.values() if obj.type == 'MESH'
                         and obj.data.shape_keys and len(obj.data.shape_keys.key_blocks) > 1]
        modified_objects = [obj for obj in inspected.values()
                            if any(mod.show_viewport and mod.type != 'ARMATURE'
                                   for mod in obj.modifiers)]
        if morph_objects and modified_objects:
            raise RuntimeError(
                'glTF export cannot preserve shape keys and apply non-Armature modifiers '
                'in the same recipe export. Shape keys: '
                + ', '.join(obj.name for obj in morph_objects)
                + '; enabled modifiers: ' + ', '.join(obj.name for obj in modified_objects)
                + '. Use a task-specific export workflow; no file was written.')
        bpy.ops.export_scene.gltf(filepath=str(output), use_selection=True, use_active_scene=True,
                                  export_format='GLB' if ext == '.glb' else 'GLTF_SEPARATE',
                                  export_apply=not morph_objects,
                                  export_morph=True, export_skins=True)
    elif ext == '.fbx':
        bpy.ops.export_scene.fbx(filepath=str(output), use_selection=True)
    elif ext in {'.usd', '.usda', '.usdc'}:
        bpy.ops.wm.usd_export(filepath=str(output), selected_objects_only=True)
    else:
        raise RuntimeError(f"Unsupported export extension: {ext}")
finally:
    bpy.ops.object.select_all(action='DESELECT')
    for obj in old_selection:
        if obj.name in bpy.data.objects:
            obj.select_set(True)
    if old_active and old_active.name in bpy.data.objects:
        bpy.context.view_layer.objects.active = old_active
if not output.is_file() or output.stat().st_size <= 0:
    raise RuntimeError('Exporter returned without a non-empty output file')
result = {
    'objects': [obj.name for obj in objects],
    'path': str(output),
    'bytes': output.stat().st_size,
    'extension': P['extension'],
    'selectionRestored': sorted(obj.name for obj in bpy.context.selected_objects),
}
print('KIMI_BLENDER_RESULT=' + json.dumps(result, ensure_ascii=False, sort_keys=True))
